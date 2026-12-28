// Colour schemes. Greys (or one quiet family) draw the structure; level[] is the only thing that means something:
// 0 fine, 1 filling up, 2 about to be late, 3 lost. The four steps differ in brightness as well as hue, so they
// stay apart in greyscale print and with red-green colour blindness. "vary" marks what you can change.
const SCHEMES = {
  graphite: {
    title: "Graphite", note: "Greys. Colour only for levels.", dark: true,
    ground: "#121314", patch: "#0d0e0f", grid: "#141617", grid2: "#1b1e1f", card: "#17191a", cardOn: "#202325", line: "#303538", text: "#d5d8d9", dim: "#8f9598", faint: "#2b2f32", cable: "#5d6468", dot: "#e8eaeb",
    level: ["#77a992", "#d8bb5d", "#ca7b2f", "#b5504c"], vary: "#d8bb5d", syntax: { label: "#d5d8d9", method: "#8f9598", target: "#b9bec0", op: "#80868a", lens: "#77a992", comment: "#80868a" },
  },
  paper: {
    title: "Paper", note: "The same idea on white.", dark: false,
    ground: "#f4f4f4", patch: "#fafafa", grid: "#f2f2f2", grid2: "#e8e8e8", card: "#ffffff", cardOn: "#f0f0f0", line: "#cdcfd0", text: "#232627", dim: "#666b6e", faint: "#e2e3e4", cable: "#a3a8ab", dot: "#232627",
    level: ["#5f927d", "#cc9a28", "#b0641f", "#8a1f22"], vary: "#a3561a", syntax: { label: "#232627", method: "#666b6e", target: "#3c4042", op: "#6f7477", lens: "#417360", comment: "#6f7477" },
  },
  night: {
    title: "Night chart", note: "From your reference image.", dark: true,
    ground: "#0e0f13", patch: "#0b0c10", grid: "#13141a", grid2: "#1e1f23", card: "#121318", cardOn: "#1b1d24", line: "#2a2c34", text: "#c4c1bc", dim: "#85868d", faint: "#24262d", cable: "#4a5561", dot: "#d9d6d0",
    level: ["#5693b3", "#d4c07f", "#c58051", "#a85058"], vary: "#c47a3a", syntax: { label: "#c4c1bc", method: "#699bb6", target: "#a9a5a0", op: "#7e8089", lens: "#79a87b", comment: "#7e8089" },
  },
  strudel: {
    title: "Strudel", note: "Strudel's own editor colours.", dark: true,
    ground: "#222222", patch: "#1b1b1b", grid: "#212121", grid2: "#2a2a2a", card: "#262626", cardOn: "#303030", line: "#414141", text: "#eeffff", dim: "#9aa3ab", faint: "#383838", cable: "#5f6b73", dot: "#eeffff",
    level: ["#89ddff", "#ffcb6b", "#f78c6c", "#d13a55"], vary: "#c3e88d", syntax: { label: "#82aaff", method: "#c792ea", target: "#c3e88d", op: "#89ddff", lens: "#ffcb6b", comment: "#8d97a8" },
  },
  ember: {
    title: "Ember", note: "One hue. Brighter is worse.", dark: true,
    ground: "#131313", patch: "#0d0d0d", grid: "#141414", grid2: "#1c1c1c", card: "#181818", cardOn: "#222222", line: "#333333", text: "#d6d6d6", dim: "#929292", faint: "#2c2c2c", cable: "#5c5c5c", dot: "#e6e6e6",
    level: ["#5d6164", "#94745a", "#d98c45", "#ffd29a"], vary: "#d98c45", syntax: { label: "#d6d6d6", method: "#929292", target: "#b8b8b8", op: "#828282", lens: "#b08a68", comment: "#828282" },
  },
  violet: {
    title: "Violet", note: "The first version, to compare.", dark: true,
    ground: "#1a1130", patch: "#140c27", grid: "#1a1131", grid2: "#241a40", card: "#241940", cardOn: "#33245a", line: "#54428a", text: "#f7ecd8", dim: "#b3a5d8", faint: "#3a2a63", cable: "#4a7fae", dot: "#fff8ea",
    level: ["#62c6ff", "#ffd94d", "#ff9a4f", "#f0483a"], vary: "#62c6ff", syntax: { label: "#f7ecd8", method: "#b3a5d8", target: "#f7ecd8", op: "#9686c4", lens: "#ff9a4f", comment: "#9686c4" },
  },
};
if (typeof module !== "undefined") module.exports = SCHEMES;
