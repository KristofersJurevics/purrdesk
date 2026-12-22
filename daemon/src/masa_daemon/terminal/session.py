"""Terminal oturumu: okuma iş parçacığı → demet (8 ms / 64 KiB) → halka tampon (2 MiB) → istemci kuyrukları.

Plan §4.5, D3, D4. Okuma iş parçacığından olay döngüsüne yalnız call_soon_threadsafe ile geçilir;
tampon ve kuyruklar yalnız döngüde değişir. İstemci kopması oturumu öldürmez. Terminal içeriği loglanmaz.
"""

import asyncio
import itertools
import logging
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from .job import Job
from .pty import Pty

LOG = logging.getLogger("masa.terminal")
BATCH_S = 0.008
BATCH_BYTES = 64 * 1024
RING_BYTES = 2 * 1024 * 1024
CLIENT_BYTES = 4 * 1024 * 1024
CLIENT_MAX_ITEMS = 4096
CUT_SCAN = 256  # kırpılan başta temiz başlangıç bu kadar baytta aranır (CSI dizileri kısadır)
_CLEAN_START = re.compile(rb"\x1b|\n")
RESET = b"\x1bc"  # yeniden oynatmanın başı: tam sıfırlama (tampon kaçış dizisinin ortasından başlayabilir)
RESYNC = object()
STALE_QUERY_S = 3.0  # kimse bağlı değilken bundan önce gelen çıktıdaki sorguları program artık beklemiyordur
INPUT_TIMEOUT_S = 2.0
MAX_INPUT_QUEUE = 64


class InputDelayed(TimeoutError):
    """Yazım süresinde bitmedi ama kuyrukta: terminal açılınca bir kez yazılır (yeniden gönderme)."""

    def __init__(self, job: Future) -> None:
        super().__init__("terminal girdisi gecikiyor")
        self._job = job

    def withdraw(self) -> bool:
        """Yazım henüz başlamadıysa kuyruktan çeker. False: başladı (ya da bitti), geri alınamaz."""
        return self._job.cancel()


class InputQueueFull(TimeoutError):
    """Kuyrukta yer açılmadı: girdi alınmadı."""


def now_ms() -> int:
    return int(time.time() * 1000)


class Ring:
    """Bayt bazlı halka tampon: en son `cap` bayt."""

    def __init__(self, cap: int = RING_BYTES) -> None:
        self.cap, self.size, self._chunks = cap, 0, deque[bytes]()

    def append(self, data: bytes) -> None:
        self._chunks.append(data)
        self.size += len(data)
        if self.size <= self.cap:
            return
        while self.size > self.cap:
            extra, first = self.size - self.cap, self._chunks[0]
            if len(first) <= extra:
                self._chunks.popleft()
                self.size -= len(first)
            else:
                self._chunks[0] = first[extra:]
                self.size -= extra
        self._align()

    def _align(self) -> None:
        """Kesilen baş çok baytlı UTF-8 karakterin ya da bir kaçış dizisinin ortasına düşmesin: devam baytları
        (10xxxxxx) ve ilk ESC ya da satır başına kadarki artık atılır (yoksa ekranın tepesinde "8;5;12m" yazardı)."""
        while self._chunks:
            first = self._chunks[0]
            i = 0
            while i < len(first) and first[i] & 0xC0 == 0x80:
                i += 1
            self.size -= i
            if i < len(first):
                # Yakında ESC ya da satır sonu yoksa baş düz metindir: dokunulmaz.
                m = _CLEAN_START.search(first, i, i + CUT_SCAN)
                cut = i if m is None else m.start() if m[0] == b"\x1b" else m.end()
                self.size -= cut - i
                if cut < len(first):
                    self._chunks[0] = first[cut:]
                    return
            self._chunks.popleft()

    def get(self) -> bytes:
        return b"".join(self._chunks)


class Client:
    """Bir terminal soketinin sınırlı kuyruğu. Taşarsa boşaltılır, yerine RESYNC konur."""

    _numbers = itertools.count()

    def __init__(self, maxsize: int = CLIENT_MAX_ITEMS) -> None:
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=maxsize)
        self.bytes = 0
        self.overflow = False
        self.dropped = 0
        self.no = next(self._numbers)  # bağlanma sırası
        self.pos = 0  # bu istemciye yollanan çıktının sonu (Session.total cinsinden)

    def _pop_oldest(self) -> None:
        old = self.queue.get_nowait()
        if isinstance(old, bytes):
            self.bytes = max(0, self.bytes - len(old))
        self.dropped += 1

    def _drain_for_resync(self) -> None:
        self.overflow, self.bytes = True, 0
        while not self.queue.empty():
            self._pop_oldest()
        self.queue.put_nowait(RESYNC)

    def push(self, item) -> None:
        if isinstance(item, bytes):
            if self.overflow:
                self.dropped += 1
                return
            if self.bytes + len(item) > CLIENT_BYTES or self.queue.full():
                self.dropped += 1
                self._drain_for_resync()
                return
            self.bytes += len(item)
            self.queue.put_nowait(item)
            return
        if isinstance(item, tuple) and item[0] == "exit":
            if self.queue.full():
                self._pop_oldest()
            self.queue.put_nowait(item)
            return
        if self.queue.full():
            self.dropped += 1
            return
        self.queue.put_nowait(item)

    async def get(self):
        item = await self.queue.get()
        if isinstance(item, bytes):
            self.bytes -= len(item)
        return item


class Session:
    def __init__(self, pty: Pty, job: Job, loop: asyncio.AbstractEventLoop,
                 on_exit: Callable[["Session"], None], cols: int, rows: int,
                 on_output: Callable[[bytes], None] | None = None) -> None:
        self.pty, self.job, self.loop, self.on_exit = pty, job, loop, on_exit
        self.cols, self.rows = cols, rows
        self._on_output = on_output
        self.ring = Ring()
        self.clients: set[Client] = set()
        self.total = 0  # PTY'den gelen toplam bayt
        self.delivered = 0  # bunun en az bir istemciye yollanan kısmı
        self._unseen: deque[tuple[float, int]] = deque()  # istemci yokken gelen demetler: (an, o andaki total)
        self.exited = False
        self.exit_code: int | None = None
        self.last_activity_at = now_ms()
        self.resyncs = 0  # test ve tanı için sayaç
        self._pending = bytearray()
        self._lock = threading.Lock()
        self._scheduled = False
        self._done = asyncio.Event()
        self._pty_close_started = False
        self.write_timeout_s = INPUT_TIMEOUT_S
        self.max_write_queue = MAX_INPUT_QUEUE
        self._writes: set[asyncio.Future] = set()  # kuyrukta ya da yazılmakta olan girdiler
        self._input = ThreadPoolExecutor(1, thread_name_prefix="pty-in")  # girdi sırası korunur
        self._reader = threading.Thread(target=self._read_loop, name="pty-out", daemon=True)
        self._reader.start()

    # --- okuma iş parçacığı ---
    def _read_loop(self) -> None:
        code: int | None = None
        try:
            while True:
                try:
                    data = self.pty.read()
                except (EOFError, OSError):
                    break
                if not data:
                    continue
                with self._lock:
                    self._pending += data
                    big, first = len(self._pending) >= BATCH_BYTES, not self._scheduled
                    self._scheduled = self._scheduled or big or first
                if big:
                    self._threadsafe(self._flush)
                elif first:
                    self._threadsafe(self.loop.call_later, BATCH_S, self._flush)
            code = self.pty.wait(2)
        except Exception:
            LOG.exception("pty okuma döngüsünde beklenmeyen hata")
        finally:
            self._threadsafe(self._finish, code)

    def _threadsafe(self, fn, *args) -> None:
        try:
            self.loop.call_soon_threadsafe(fn, *args)
        except RuntimeError:  # döngü kapanmış: daemon iniyor
            pass

    # --- olay döngüsü ---
    def _flush(self) -> None:
        with self._lock:
            data, self._pending, self._scheduled = bytes(self._pending), bytearray(), False
        if not data:
            return
        self.ring.append(data)
        self.total += len(data)
        self.last_activity_at = now_ms()
        if self.delivered and not self.clients:
            now = time.monotonic()
            if self._unseen and now - self._unseen[-1][0] < 0.1:  # sel altında liste büyümesin
                self._unseen[-1] = (self._unseen[-1][0], self.total)
            else:
                self._unseen.append((now, self.total))
            self._age_unseen(now)
        if self._on_output is not None:
            self._on_output(data)
        for c in self.clients:
            c.push(data)

    def _finish(self, code: int | None) -> None:
        if self.exited:
            return
        self._flush()
        self.exited, self.exit_code = True, code
        self.job.close()  # kabuk çıktıysa geride kalan alt süreçler de ölür
        self._start_pty_close()
        self._input.shutdown(wait=False, cancel_futures=True)
        for c in self.clients:
            c.push(("exit", code))
        self._done.set()
        self.on_exit(self)

    def _start_pty_close(self) -> None:
        """pywinpty close() en az 0.1 sn uyur: olay döngüsünü bloklamadan arka planda tek kez kapat."""
        if self._pty_close_started:
            return
        self._pty_close_started = True
        try:
            self.loop.create_task(asyncio.to_thread(self.pty.close))
        except RuntimeError:  # döngü kapanmış
            threading.Thread(target=self.pty.close, name="pty-close", daemon=True).start()

    async def _close_pty(self) -> None:
        if self._pty_close_started:
            return
        self._pty_close_started = True
        await asyncio.to_thread(self.pty.close)

    def attach(self) -> tuple[Client, tuple[bytes, bytes]]:
        """İstemciyi ekler; yeniden oynatılacak tamponu (bkz. replay) aynı anda döndürür."""
        client = Client()
        self.clients.add(client)
        if self.exited:
            client.push(("exit", self.exit_code))
        client.pos = self.total
        return client, self.replay()

    def replay(self) -> tuple[bytes, bytes]:
        """(sıfırlama + daha önce iletilmiş kısım, hiç iletilmemiş kuyruk). İlkindeki sorgular eskidir, arayüz
        yanıtlamaz; ikincisi canlı çıktıdır (ör. yeni terminalde ConPTY'nin yanıt bekleyen açılış sorgusu).
        Terminal ekrandan çıktıktan sonra gelen ve STALE_QUERY_S'den eski çıktı da eski sayılır: sorguyu soran program
        çoktan vazgeçmiş ya da bitmiştir, geç yanıt kabuğa çöp yazı olarak düşer. Hiç bağlanılmamış terminalde
        (`delivered == 0`) açılış sorgusu ne kadar beklese de yanıtlanır."""
        self._age_unseen(time.monotonic())
        data = self.ring.get()
        old = max(0, len(data) - (self.total - self.delivered))
        return RESET + data[:old], data[old:]

    def _age_unseen(self, now: float) -> None:
        while self._unseen and now - self._unseen[0][0] > STALE_QUERY_S:
            self.delivered = max(self.delivered, self._unseen.popleft()[1])

    def sent(self, client: Client, size: int = 0) -> None:
        """`size` bayt daha (ya da attach/resync anlık görüntüsü) istemciye yollandı."""
        client.pos += size
        self.delivered = max(self.delivered, client.pos)

    def answers_queries(self, client: Client) -> bool:
        """Program sorgusunu birden çok istemci yanıtlamasın: en eski bağlı istemci yanıtlar."""
        return client is min(self.clients, key=lambda c: c.no, default=client)

    def detach(self, client: Client) -> None:
        self.clients.discard(client)

    async def write(self, text: str) -> None:
        """Girdiyi sıraya koyar ve yazılmasını en çok `write_timeout_s` bekler. InputQueueFull: alınmadı;
        InputDelayed: sırada. Süreç çıktıysa sessizce döner."""
        deadline = self.loop.time() + self.write_timeout_s
        while not self.exited and len(self._writes) >= self.max_write_queue:
            left = deadline - self.loop.time()
            if left <= 0:
                raise InputQueueFull("terminal girdi kuyruğu dolu")
            await asyncio.wait(set(self._writes), timeout=left, return_when=asyncio.FIRST_COMPLETED)
        if self.exited:
            return
        job = self._input.submit(self.pty.write, text)
        fut = asyncio.wrap_future(job, loop=self.loop)
        self._writes.add(fut)
        fut.add_done_callback(self._write_done)
        done, _ = await asyncio.wait({fut}, timeout=self.write_timeout_s)
        if not done:
            raise InputDelayed(job)
        if fut.cancelled():  # süreç çıktı, kuyruk boşaltıldı
            return
        try:
            fut.result()
        except (EOFError, OSError, RuntimeError):  # süreç az önce öldü
            pass

    def _write_done(self, fut: asyncio.Future) -> None:
        self._writes.discard(fut)
        if not fut.cancelled():
            fut.exception()  # beklenmeyen sonucun istisnası alınmış sayılsın

    def resize(self, cols: int, rows: int) -> None:
        if not self.exited:
            self.cols, self.rows = cols, rows
            self.pty.resize(cols, rows)

    def nudge(self) -> None:
        """Boyut dürtmesi (D3): sütun −1, sonra geri; TUI kendini baştan çizer."""
        if not self.exited and self.cols > 1:
            self.pty.resize(self.cols - 1, self.rows)
            self.pty.resize(self.cols, self.rows)

    async def _ask_exit(self, grace: float) -> None:
        try:
            await self.write("\x03")
            await self.write("exit\r")
            await asyncio.wait_for(self._done.wait(), grace)
        except TimeoutError:
            LOG.info("terminal nazik kapanmadı; süreç ağacı sonlandırılıyor")

    async def close(self, force: bool, grace: float = 2.0, finish_timeout: float = 5.0) -> None:
        """Nazik (Ctrl+C, exit) → en çok `grace` sn → Job'u kapat (ağaç ölür)."""
        try:
            if not self.exited and not force:
                await self._ask_exit(grace)
        finally:  # donmuş terminalde ve görev iptalinde de süreç ağacı ölür
            if not self.exited:
                await asyncio.to_thread(self.job.close)
        try:
            await asyncio.wait_for(self._done.wait(), finish_timeout)
        except TimeoutError:  # okuyucu EOF görmediyse tutamağı kapatıp uyandır
            await self._close_pty()
            try:
                await asyncio.wait_for(self._done.wait(), finish_timeout)
            except TimeoutError:
                LOG.warning("terminal kapanışı zaman aşımına uğradı; zorla bitiriliyor")
                self._finish(self.exit_code)
