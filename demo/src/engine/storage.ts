// Reads the same index.sift and docs.json that Python writes. See sift/storage.py
// for the layout.

export const FIELDS = ["title", "page", "body"] as const;
const HEADER_SIZE = 14;
const VERSION = 1;

export type Document = { url: string; title: string; page: string; body: string };

/** For one document: the positions of a term in each field. */
export type Positions = number[][];

export class Reader {
  data: Uint8Array;
  position: number;

  constructor(data: Uint8Array, position = 0) {
    this.data = data;
    this.position = position;
  }

  varint(): number {
    let value = 0;
    let shift = 0;
    for (;;) {
      const byte = this.data[this.position++];
      value |= (byte & 0x7f) << shift;
      if (byte < 0x80) return value;
      shift += 7;
    }
  }

  deltas(): number[] {
    const numbers = new Array<number>(this.varint());
    let current = 0;
    for (let i = 0; i < numbers.length; i++) {
      current += this.varint();
      numbers[i] = current;
    }
    return numbers;
  }

  take(length: number): Uint8Array {
    const chunk = this.data.subarray(this.position, this.position + length);
    this.position += length;
    return chunk;
  }
}

export class Index {
  documents: Document[];
  lengths: number[][] = [];
  averageLengths: number[];
  terms: string[] = [];
  frequencies: number[] = [];
  private offsets: number[] = [];
  private postings: Uint8Array;
  private numbers = new Map<string, number>();

  constructor(data: Uint8Array, docsJson: Uint8Array) {
    const header = new DataView(data.buffer, data.byteOffset, HEADER_SIZE);
    if (String.fromCharCode(...data.subarray(0, 4)) !== "SIFT") throw new Error("Not a sift index");
    if (header.getUint16(4, true) !== VERSION) throw new Error("Unsupported index version");
    if (header.getUint32(6, true) !== crc32(data.subarray(HEADER_SIZE))) throw new Error("Index is damaged");
    if (header.getUint32(10, true) !== crc32(docsJson)) throw new Error("docs.json is from a different build");

    const reader = new Reader(data, HEADER_SIZE);
    const documentCount = reader.varint();
    for (let i = 0; i < documentCount; i++) {
      this.lengths.push(FIELDS.map(() => reader.varint()));
    }

    const decoder = new TextDecoder();
    const termCount = reader.varint();
    let previous = new Uint8Array();
    let offset = 0;
    for (let i = 0; i < termCount; i++) {
      const shared = reader.varint();
      const added = reader.take(reader.varint());
      const term = new Uint8Array(shared + added.length);
      term.set(previous.subarray(0, shared));
      term.set(added, shared);
      previous = term;

      const text = decoder.decode(term);
      this.numbers.set(text, i);
      this.terms.push(text);
      this.frequencies.push(reader.varint());
      this.offsets.push(offset);
      offset += reader.varint();
    }

    this.postings = data.subarray(reader.position);
    this.documents = JSON.parse(decoder.decode(docsJson)) as Document[];
    this.averageLengths = FIELDS.map(
      (_, field) => this.lengths.reduce((sum, length) => sum + length[field], 0) / Math.max(documentCount, 1),
    );
  }

  find(term: string): number | undefined {
    return this.numbers.get(term);
  }

  withPrefix(prefix: string): number[] {
    return this.terms.flatMap((term, number) => (term.startsWith(prefix) ? [number] : []));
  }

  read(term: number): Map<number, Positions> {
    const reader = new Reader(this.postings, this.offsets[term]);
    const found = new Map<number, Positions>();
    let document = 0;
    for (let i = 0; i < this.frequencies[term]; i++) {
      document += reader.varint();
      found.set(document, FIELDS.map(() => reader.deltas()));
    }
    return found;
  }
}

function crc32(data: Uint8Array): number {
  let crc = ~0;
  for (const byte of data) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return ~crc >>> 0;
}
