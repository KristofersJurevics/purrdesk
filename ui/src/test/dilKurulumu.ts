// Birim testlerinin dil kurulumu. Arayüzün tek dil ayarı yok: dil `navigator.language`'dan gelir (Windows dili
// Türkçe ise TR, değilse EN). Bu yüzden testler makinenin diline göre farklı sonuç veriyordu: Türkçe Windows'ta
// geçen 9 test, İngilizce makinede ve yayın kapısında (windows-latest, en-US; Node 20'de `navigator` hiç yok)
// düşüyordu. Testler Türkçe metin beklediği için varsayılanı burada tr-TR'ye sabitliyoruz; İngilizceyi deneyen
// test kendi içinde `vi.stubGlobal("navigator", { language: "en-US" })` ile değiştirir.
const DIL = "tr-TR";

if (typeof globalThis.navigator === "undefined") {
  Object.defineProperty(globalThis, "navigator", {
    // Node 20'de genel `navigator` yok; Node 22'nin verdiği alanlarla aynı biçimde kuruyoruz ki `navigator`
    // varsa userAgent/platform okuyan kod (ör. kısayol ipuçları) düşmesin.
    value: {
      language: DIL,
      languages: [DIL],
      userAgent: `Node.js/${process.versions.node.split(".")[0]}`,
      platform: process.platform,
      hardwareConcurrency: 1,
    },
    configurable: true,
    writable: true,
  });
} else {
  Object.defineProperty(globalThis.navigator, "language", { value: DIL, configurable: true });
  Object.defineProperty(globalThis.navigator, "languages", { value: [DIL], configurable: true });
}
