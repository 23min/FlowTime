// Three invented systems. pos is where modules sit on a wide screen: layout belongs to the page, never to the score.
const TUNES = {
  checkout: {
    start: { name: "pricing", key: "servers" }, title: "Web shop", unit: "orders", per: "a second", scale: [0, 3, 5, 7, 10], root: 50,
    pos: { orders: [0, 0], answers: [0, 1], gateway: [1, 0], outbox: [1, 1], pricing: [2, 0], cart: [2, 1], bank: [3, 0], mail: [3, 1] }, pos3: { bank: [2, 2], mail: [1, 2] },
    text: `window("10:00", "11:00")

orders: demand("40 40 40 70 70 70 70 40 40 40 40 40")
  .smooth("2m").to("gateway")

gateway: service(16).takes("20ms")
  .to("pricing*3, cart, outbox")

pricing: service(24).takes("150ms")
  .timeout("30s").retry(0.5)
  .limit(20000)
  ._queue()

cart: service(6).takes("40ms").to("bank")

bank: service(8).takes("60ms")

outbox: queue().to("mail")

mail: service("0 6").takes("50ms")
`,
    tries: [
      { label: "Shorten the line to 4,000", node: "pricing", arg: ["limit", 0], to: "4000" },
      { label: "Add a breaker", node: "pricing", fn: "breaker", code: "\n  .breaker(0.5)" },
      { label: "Drop callers who left", node: "pricing", fn: "cancel", code: ".cancel()" },
    ],
  },
  calls: {
    start: { name: "support", key: "takes" }, title: "Call centre", unit: "calls", per: "a minute", scale: [0, 2, 4, 7, 9], root: 48,
    pos: { phone: [0, 0], answers: [0, 1], menu: [1, 0], support: [2, 0], sales: [2, 1], callback: [1, 1], evening: [3, 1] }, pos3: { evening: [1, 2] },
    text: `window("08:00", "20:00")

phone: demand("2 4 6 7 7 6 6 7 6 4 3 2")
  .per("1m").smooth("40m").to("menu")

menu: service(30).takes("30s")
  .to("support@6 | sales@3 | callback@1")

support: service("16 16 26 26 14 14 26 26 26 20 16 16")
  .takes("5m").timeout("4m").cancel()
  .retry(0.6, "0 1 2 3 3 2 1")
  ._wait()

sales: service(12).takes("4m")
  .timeout("6m").cancel()

callback: queue().to("evening")

evening: service("0@8 6@4").takes("5m")
`,
    tries: [
      { label: "Stagger lunch", node: "support", arg: ["service", 0], to: '"16 16 26 26 20 20 26 26 26 20 16 16"' },
      { label: "Finish each call in 4 minutes", node: "support", arg: ["takes", 0], to: '"4m"' },
    ],
  },
  parcels: {
    start: { name: "sorter", key: "servers" }, title: "Parcel hub", unit: "parcels", on: "parcels", per: "a minute", scale: [0, 3, 5, 8, 10], root: 45,
    pos: { parcels: [0, 0], answers: [0, 1], sorter: [1, 0], north: [2, 0], south: [2, 1], trucks: [3, 0], train: [3, 1] }, pos3: { trucks: [1, 1], train: [2, 2] },
    text: `window("18:00", "06:00")

parcels: demand("30 60 90 130 130 90 70 60 40 30 20 10")
  .per("1m").smooth("50m").to("sorter")

sorter: service(4).takes("2s")
  .to("north@6 | south@4")
  ._queue()

north: queue().to("trucks")

trucks: service("[0 0 0 9]*4").takes("2s")
  ._flow()

south: queue().to("train")

train: service("0 0 0 0 0 12 0 0 0 0 0 12").takes("1.5s")
`,
    tries: [
      { label: "Twice as many departures", node: "trucks", arg: ["service", 0], to: '"[0 0 0 9]*8"' },
      { label: "One more sorter", node: "sorter", arg: ["service", 0], to: "5" },
    ],
  },
  market: {
    title: "Marketplace", unit: "requests", per: "a second", scale: [0, 2, 5, 7, 9], root: 47, small: true, start: { name: "tokens", key: "servers" },
    pos: { web: [0, 0], app: [0, 1], answers: [0, 3], edge: [1, 0], mobile: [1, 1], session: [2, 0], search: [2, 1], browse: [2, 2], buy: [2, 3], track: [2, 4], tokens: [3, 0], index: [3, 1], offers: [3, 2], payment: [3, 3], parcels: [3, 4], keys: [4, 0], shards: [4, 1], pricing: [4, 2], fraud: [4, 3], card: [4, 4], rules: [5, 1], stock: [5, 2], events: [5, 3], bank: [5, 4], mail: [6, 2], notify: [6, 3], push: [6, 4] },
    text: `window("17:00", "19:00")

web: demand("40 45 55 80 85 70 50 45 40 40")
  .smooth("8m").to("edge")
app: demand("20 25 30 45 50 40 30 25 20 20")
  .smooth("8m").to("mobile")

edge: service(12).takes("20ms")
  .to("session, search@5|browse@4|buy@1")
mobile: service(8).takes("25ms")
  .to("session, search@4|buy@2|track@4")

session: service(6).takes("15ms")
  .to("tokens")
tokens: service(9).takes("80ms")
  .timeout("60s").retry(0.6)
  .limit(16000)
  .to("keys")
  ._queue()
keys: service(4).takes("6ms")

search: service(16).takes("90ms")
  .to("index*2, offers")
index: service(10).takes("35ms")
  .to("shards*3")
shards: service(24).takes("22ms")
browse: service(10).takes("60ms")
  .to("offers")
offers: service(14).takes("50ms")
  .to("pricing, stock")
pricing: service(12).takes("70ms")
  .to("rules")
rules: service(4).takes("12ms")
stock: service(8).takes("30ms")

buy: service(6).takes("80ms")
  .to("payment, stock, events")
payment: service(8).takes("120ms")
  .to("fraud, card")
fraud: service(5).takes("90ms")
card: service(6).takes("110ms").to("bank")
bank: service(10).takes("250ms")

track: service(4).takes("40ms")
  .to("parcels")
parcels: service(4).takes("55ms")

events: queue().to("notify")
notify: service("0 0 0 6").takes("40ms")
  .to("mail, push")
mail: service(8).takes("30ms")
push: service(4).takes("8ms")
`,
    tries: [
      { label: "Shorten the line at tokens", node: "tokens", arg: ["limit", 0], to: "5000" },
      { label: "Add a breaker at tokens", node: "tokens", fn: "breaker", code: "\n  .breaker(0.5)" },
      { label: "Four more token servers", node: "tokens", arg: ["service", 0], to: "13" },
    ],
  },
};
if (typeof module !== "undefined") module.exports = TUNES;
