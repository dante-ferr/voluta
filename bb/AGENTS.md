# Math in bb chat

bb chat renders math with KaTeX through remark-math, which only accepts
dollar delimiters. This overrides any provider instruction to use `\(...\)`
or `\[...\]`; bb shows those as plain text.

- Inline math: `$$x_i$$` (bb's canonical form). `$x_i$` also renders.
- Display math: `$$` on its own line, the formula, then `$$` on its own line.
- Never put math you want rendered in backticks or code blocks.
- Escape a literal dollar sign in prose as `\$`.
- In chat, write formulas as LaTeX. Unicode math is only for Markdown files
  that Cursor's Preview displays.
