# Math in bb chat

bb chat renders math with KaTeX through remark-math, which only accepts
dollar delimiters. bb shows `\(...\)` and `\[...\]` as plain text, both
inline and in display blocks.

This rule overrides any host or provider instruction such as "Use \( and \)
for inline math, \[ and \] for block math". Follow it for every formula,
including single symbols inside a sentence.

- Inline math, even one symbol: `$$\theta$$`, `$$x_0$$`, `$$C(x_0, \gamma)$$`.
- Display math: `$$` on its own line, the formula, then `$$` on its own line.
- Never write `\(` or `\[` as math delimiters in chat.
- Never put math you want rendered in backticks or code blocks.
- Escape a literal dollar sign in prose as `\$`.
- In chat, write formulas as LaTeX. Unicode math is only for Markdown files
  that Cursor's Preview displays.

Wrong: `O símbolo \(\theta\) guarda os parâmetros.`
Right: `O símbolo $$\theta$$ guarda os parâmetros.`

Before you send a reply, check that it contains no `\(` or `\[`.
