// "Masa" açılış işareti: kedi mürekkep damlası gibi merkezden açılır, sözcük ardından soldan sağa yazılır.
// Tek hareket (clip-path), toplam 1,1 sn; hareketi azaltta sabit durur.
import logoDark from "../assets/logo-beyaz.png";
import logoLight from "../assets/logo-siyah.png";

export function BrandMark({ animated = true }: { animated?: boolean }) {
  return (
    <span className="acilis-marka" role="img" aria-label="Purrdesk" data-animated={animated}>
      <span className="acilis-kedi" aria-hidden="true">
        <img className="logo-on-dark" src={logoDark} alt="" draggable={false} />
        <img className="logo-on-light" src={logoLight} alt="" draggable={false} />
      </span>
      <span className="acilis-soz" aria-hidden="true">Purrdesk</span>
    </span>
  );
}
