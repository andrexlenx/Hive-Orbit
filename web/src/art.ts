// The drawings, as files and as pictures of a page.

const FILES = import.meta.glob<string>("./art/*.svg", { query: "?url", import: "default", eager: true });

export async function readDrawing(file: string): Promise<SVGSVGElement> {
  const response = await fetch(FILES[`./art/${file}.svg`]!);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return new DOMParser().parseFromString(await response.text(), "image/svg+xml").documentElement as unknown as SVGSVGElement;
}

const pictures = new Map<string, Promise<string>>();

/** The address of a drawing without its sky, made once. */
export function picture(file: string): Promise<string> {
  let made = pictures.get(file);
  if (!made) pictures.set(file, made = readDrawing(file).then((svg) => {
    for (const sky of svg.querySelectorAll("[data-part=background], [data-part=space], [data-part=stars]")) sky.remove();
    return URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" }));
  }));
  return made;
}
