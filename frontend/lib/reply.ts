const RULE = /^\s*\|?[\s:|-]*-{2,}[\s:|-]*$/;

/** A model's reply as plain lines. Tables, headings and bullets it writes anyway become readable text. */
export function tidy(reply: string): string {
  const lines = reply.split("\n");
  return lines
    .flatMap((line, i) => {
      if (line.includes("|") && RULE.test(line)) return [];
      if (/^\s*\|/.test(line)) {
        if (RULE.test(lines[i + 1] ?? "")) return []; // the column names
        const cells = line.split("|").map((cell) => cell.trim());
        return [`• ${cells.filter(Boolean).join(" · ")}`];
      }
      return [line.replace(/^\s*#{1,6}\s+/, "").replace(/^\s*[-*]\s+/, "• ")];
    })
    .join("\n");
}
