// The parts of numpy.random.default_rng that examples/false_alpha.py uses, with the
// same streams: SeedSequence, PCG64, ziggurat normals and bounded integers.
// Follows NumPy (BSD 3-Clause) and PCG by Melissa O'Neill (MIT). See the third-party notices.
// Tests compare the results with NumPy.

const mulHigh = (a: number, b: number) => {
  const a0 = a & 0xffff;
  const a1 = a >>> 16;
  const b0 = b & 0xffff;
  const b1 = b >>> 16;
  const mid = a1 * b0 + ((a0 * b0) >>> 16);
  const low = a0 * b1 + (mid & 0xffff);
  return (a1 * b1 + Math.floor(mid / 65536) + Math.floor(low / 65536)) >>> 0;
};

/** numpy.random.SeedSequence(seed, spawn_key=key).generate_state(4, uint64), as 32-bit words. */
function seedWords(seed: number, key: number[]) {
  let hash = 0x43b0d7e5;
  const scramble = (value: number) => {
    value ^= hash;
    hash = Math.imul(hash, 0x931e8875);
    value = Math.imul(value, hash);
    return value ^ (value >>> 16);
  };
  const mix = (x: number, y: number) => {
    const z = (Math.imul(0xca01f9dd, x) - Math.imul(0x4973f715, y)) | 0;
    return z ^ (z >>> 16);
  };
  const entropy = [seed >>> 0, Math.floor(seed / 2 ** 32), 0, 0, ...key];
  const pool = entropy.slice(0, 4).map(scramble);
  for (let from = 0; from < 4; from++) {
    for (let to = 0; to < 4; to++) if (from !== to) pool[to] = mix(pool[to], scramble(pool[from]));
  }
  for (const word of entropy.slice(4)) {
    for (let to = 0; to < 4; to++) pool[to] = mix(pool[to], scramble(word));
  }
  let out = 0x8b51f9dd;
  return Array.from({ length: 8 }, (_, i) => {
    let word = pool[i % 4] ^ out;
    out = Math.imul(out, 0x58f38ded);
    word = Math.imul(word, out);
    return (word ^ (word >>> 16)) >>> 0;
  });
}

// Tables for the ziggurat method with 256 layers.
const TAIL = 3.654152885361009;
const AREA = 0.004928673233974655;
const density = (x: number) => Math.exp(-0.5 * x * x);
const edge = new Float64Array(257);
edge[256] = AREA / density(TAIL);
edge[255] = TAIL;
for (let i = 254; i > 0; i--) edge[i] = Math.sqrt(-2 * Math.log(AREA / edge[i + 1] + density(edge[i + 1])));
const width = new Float64Array(256);
const inside = new Float64Array(256);
const height = new Float64Array(256);
for (let i = 0; i < 256; i++) {
  const x = i ? edge[i] : edge[256];
  width[i] = x / 2 ** 52;
  inside[i] = Math.floor(((i ? edge[i - 1] : TAIL) / x) * 2 ** 52);
  height[i] = i ? density(x) : 1;
}

export class Random {
  // 128-bit state and increment, lowest 32 bits first.
  private s0 = 0;
  private s1 = 0;
  private s2 = 0;
  private s3 = 0;
  private c: number[];
  private low = 0;
  private high = 0;
  private spare = -1;

  /** The generator NumPy makes from SeedSequence(seed, spawn_key=key). */
  constructor(seed: number, ...key: number[]) {
    const w = seedWords(seed, key);
    // Words 0 to 3 are the start and 4 to 7 the stream, each as (high, low) pairs of 64 bits.
    const [c3, c2, c1, c0] = [w[5], w[4], w[7], w[6]];
    this.c = [(c0 << 1) | 1, (c1 << 1) | (c0 >>> 31), (c2 << 1) | (c1 >>> 31), (c3 << 1) | (c2 >>> 31)].map((v) => v >>> 0);
    this.step();
    const start = [w[2], w[3], w[0], w[1]];
    let carry = 0;
    const add = (a: number, b: number) => {
      const sum = a + b + carry;
      carry = sum >= 2 ** 32 ? 1 : 0;
      return sum >>> 0;
    };
    this.s0 = add(this.s0, start[0]);
    this.s1 = add(this.s1, start[1]);
    this.s2 = add(this.s2, start[2]);
    this.s3 = add(this.s3, start[3]);
    this.step();
  }

  /** state = state * 0x2360ed051fc65da44385df649fccf645 + increment, modulo 2^128. */
  private step() {
    const { s0, s1, s2, s3, c } = this;
    const m0 = 0x9fccf645;
    const m1 = 0x4385df64;
    const m2 = 0x1fc65da4;
    const m3 = 0x2360ed05;
    let sum = (Math.imul(s0, m0) >>> 0) + c[0];
    this.s0 = sum >>> 0;
    sum = Math.floor(sum / 2 ** 32) + mulHigh(s0, m0) + (Math.imul(s0, m1) >>> 0) + (Math.imul(s1, m0) >>> 0) + c[1];
    this.s1 = sum >>> 0;
    sum =
      Math.floor(sum / 2 ** 32) + mulHigh(s0, m1) + mulHigh(s1, m0) +
      (Math.imul(s0, m2) >>> 0) + (Math.imul(s1, m1) >>> 0) + (Math.imul(s2, m0) >>> 0) + c[2];
    this.s2 = sum >>> 0;
    this.s3 =
      (Math.floor(sum / 2 ** 32) + mulHigh(s0, m2) + mulHigh(s1, m1) + mulHigh(s2, m0) +
        Math.imul(s0, m3) + Math.imul(s1, m2) + Math.imul(s2, m1) + Math.imul(s3, m0) + c[3]) >>> 0;
  }

  /** Puts the next 64 random bits into `high` and `low`. */
  private next() {
    this.step();
    let a = (this.s2 ^ this.s0) >>> 0;
    let b = (this.s3 ^ this.s1) >>> 0;
    let turn = this.s3 >>> 26;
    if (turn >= 32) {
      [a, b] = [b, a];
      turn -= 32;
    }
    this.low = turn ? ((a >>> turn) | (b << (32 - turn))) >>> 0 : a;
    this.high = turn ? ((b >>> turn) | (a << (32 - turn))) >>> 0 : b;
  }

  private uniform() {
    this.next();
    return (this.high * 2 ** 21 + (this.low >>> 11)) / 2 ** 53;
  }

  normal(): number {
    for (;;) {
      this.next();
      const layer = this.low & 255;
      const size = (this.high & 0x1fffffff) * 2 ** 23 + (this.low >>> 9);
      const x = (this.low & 256 ? -size : size) * width[layer];
      if (size < inside[layer]) return x;
      if (layer === 0) {
        for (;;) {
          const far = -Math.log1p(-this.uniform()) / TAIL;
          const y = -Math.log1p(-this.uniform());
          if (y + y > far * far) return Math.floor(size / 256) & 1 ? -(TAIL + far) : TAIL + far;
        }
      }
      if ((height[layer - 1] - height[layer]) * this.uniform() + height[layer] < density(x)) return x;
    }
  }

  private word() {
    if (this.spare >= 0) {
      const word = this.spare;
      this.spare = -1;
      return word;
    }
    this.next();
    this.spare = this.high;
    return this.low;
  }

  /** A whole number from 0 up to, not including, `size`. */
  below(size: number): number {
    const limit = 2 ** 32 % size;
    for (;;) {
      const product = this.word() * size;
      if (product % 2 ** 32 >= limit) return Math.floor(product / 2 ** 32);
    }
  }

  /** The set drawn by Generator.choice(size, count, replace=False). */
  pick(size: number, count: number): number[] {
    const found: number[] = [];
    for (let top = size - count; top < size; top++) {
      const value = this.below(top + 1);
      found.push(found.includes(value) ? top : value);
    }
    for (let i = count - 1; i > 0; i--) this.below(i + 1); // NumPy shuffles the result.
    return found;
  }
}
