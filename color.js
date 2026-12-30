// Цвет NFT-юзернейма: первые 4 байта SHA-256(ник), little-endian, остаток от деления на 20
const COLORS = [
  ["Оливковый", "#8f9a3a"], ["Бирюзовый", "#2a7e72"], ["Индиго", "#5a66d2"], ["Океанический синий", "#2f6fc4"],
  ["Песочный", "#968a5a"], ["Сиреневый", "#8a66de"], ["Чёрный", "#363738"], ["Серый", "#7b828c"],
  ["Кирпичный", "#964e4e"], ["Оранжевый", "#d2724e"], ["Лососевый", "#de665a"], ["Орхидея", "#ba66d2"],
  ["Мятный", "#42a272"], ["Циан", "#2497ad"], ["Зелёный", "#42a24e"], ["Золотой", "#c39a3c"],
  ["Коричневый", "#8a6048"], ["Сливовый", "#725a96"], ["Голубой", "#368aea"], ["Розовый", "#d9609a"],
];
const BLACK = 6;

const SHA_K = [], SHA_H = [];
for (let n = 2; SHA_K.length < 64; n++) {
  let prime = true;
  for (let d = 2; d * d <= n; d++) if (n % d === 0) prime = false;
  if (!prime) continue;
  const frac = (x) => ((x - Math.floor(x)) * 4294967296) | 0;
  if (SHA_H.length < 8) SHA_H.push(frac(Math.sqrt(n)));
  SHA_K.push(frac(Math.cbrt(n)));
}

// Ник не длиннее 55 символов помещается в один блок, поэтому считаем ровно один
const shaW = new Int32Array(64);
function colorId(nick) {
  const w = shaW.fill(0), len = nick.length;
  for (let i = 0; i < len; i++) w[i >> 2] |= nick.charCodeAt(i) << (24 - (i % 4) * 8);
  w[len >> 2] |= 0x80 << (24 - (len % 4) * 8);
  w[15] = len * 8;
  const r = (x, n) => (x >>> n) | (x << (32 - n));
  for (let i = 16; i < 64; i++) {
    const a = w[i - 15], b = w[i - 2];
    w[i] = w[i - 16] + (r(a, 7) ^ r(a, 18) ^ (a >>> 3)) + w[i - 7] + (r(b, 17) ^ r(b, 19) ^ (b >>> 10));
  }
  let [a, b, c, d, e, f, g, h] = SHA_H;
  for (let i = 0; i < 64; i++) {
    const t1 = (h + (r(e, 6) ^ r(e, 11) ^ r(e, 25)) + ((e & f) ^ (~e & g)) + SHA_K[i] + w[i]) | 0;
    const t2 = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
    h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
  }
  const x = (a + SHA_H[0]) >>> 0;
  const le = ((x & 255) * 16777216) + ((x >>> 8 & 255) << 16) + ((x >>> 16 & 255) << 8) + (x >>> 24);
  return le % 20;
}

function normalize(s) {
  return s.trim().toLowerCase().replace(/^(https?:\/\/)?(t\.me\/|fragment\.com\/username\/)/, "").split(/[?/]/)[0].replace(/^@+/, "").replace(/\.t\.me$/, "");
}

// Правила обычного ника: 5–32 символа, a-z 0-9 _, первая буква, без __ и _ в конце
function isValid(n) {
  return /^[a-z][a-z0-9_]{3,30}[a-z0-9]$/.test(n) && !n.includes("__");
}
