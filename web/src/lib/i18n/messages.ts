/** Shape of the page texts. Both languages must fill every key: TypeScript enforces it. */
export interface Messages {
  langName: string;
  brand: string;
  switchTo: string;
  expired: { title: string; body: string };
  notFound: { title: string; body: string };
  unavailable: { title: string; body: string };
  home: { title: string; body: string };
}
