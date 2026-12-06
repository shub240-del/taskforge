# Add `Result.output_lines` to `click.testing`

`click.testing.Result` MUST gain a read-only property `output_lines` returning
`list[str]`: the value of `Result.output` split into lines (no trailing newline
characters). An empty output MUST yield `[]`.
