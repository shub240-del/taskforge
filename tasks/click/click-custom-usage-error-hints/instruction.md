# Custom Usage Error Hints

## Background
CLI users often encounter usage errors that are technically correct but lack actionable advice. By allowing developers to attach a specific "hint" to `UsageError` and its subclasses, Click can provide more helpful feedback, guiding users toward the correct command or parameter usage without cluttering the main error message.

## Requirements

**R1.** `UsageError.__init__` MUST be updated to accept an optional `hint: str | None = None` parameter as its third argument. The signature MUST be `(self, message: str, ctx: Context | None = None, hint: str | None = None)`.

**R2.** `UsageError` MUST store the provided hint in an attribute named `hint`. This attribute SHOULD be typed as `t.Final[str | None]`.

**R3.** `UsageError.show` MUST be updated to print the hint if it is not `None`. The hint MUST be printed on a new line immediately following the main error message line. It MUST be prefixed with the translated string `"Hint: "` (using `_()`). The hint line MUST use the same `file` and `color` settings as the main error message.

**R4.** `BadParameter.__init__` MUST be updated to accept `hint: str | None = None` as its fifth argument. The signature MUST be `(self, message: str, ctx: Context | None = None, param: Parameter | None = None, param_hint: cabc.Sequence[str] | str | None = None, hint: str | None = None)`. It MUST pass this hint to the `super().__init__` call.

**R5.** `MissingParameter.__init__` MUST be updated to accept `hint: str | None = None` as its sixth argument. The signature MUST be `(self, message: str | None = None, ctx: Context | None = None, param: Parameter | None = None, param_hint: cabc.Sequence[str] | str | None = None, param_type: str | None = None, hint: str | None = None)`. It MUST pass this hint to the `super().__init__` call.

**R6.** `NoSuchOption.__init__` MUST be updated to accept `hint: str | None = None` as its fifth argument. The signature MUST be `(self, option_name: str, message: str | None = None, possibilities: cabc.Iterable[str] | None = None, ctx: Context | None = None, hint: str | None = None)`. It MUST pass this hint to the `super().__init__` call.

**R7.** `NoSuchCommand.__init__` MUST be updated to accept `hint: str | None = None` as its fifth argument. The signature MUST be `(self, command_name: str, message: str | None = None, possibilities: cabc.Iterable[str] | None = None, ctx: Context | None = None, hint: str | None = None)`. It MUST pass this hint to the `super().__init__` call.

**R8.** `BadOptionUsage.__init__` MUST be updated to accept `hint: str | None = None` as its fourth argument. The signature MUST be `(self, option_name: str, message: str, ctx: Context | None = None, hint: str | None = None)`. It MUST pass this hint to the `super().__init__` call.

**R9.** `NoArgsIsHelpError.show` MUST be updated to print the hint if present, following the same logic as `UsageError.show` (prefixed with `"Hint: "`), but using `err=True` and `self.ctx.color` as per its existing implementation.

## Examples

### Example 1: Basic UsageError with Hint
```python
raise UsageError("Invalid configuration", hint="Check your .env file for missing keys.")
# Output:
# Error: Invalid configuration
# Hint: Check your .env file for missing keys.
```

### Example 2: BadParameter with Hint
```python
raise BadParameter("Must be even", param=my_param, hint="Try using 2, 4, or 6.")
# Output:
# Error: Invalid value for '--count': Must be even
# Hint: Try using 2, 4, or 6.
```

### Example 3: MissingParameter with Hint
```python
raise MissingParameter(param=my_param, hint="This option is required when --mode is 'sync'.")
# Output:
# Error: Missing option '--target'.
# Hint: This option is required when --mode is 'sync'.
```

## Constraints
- Do not add any new dependencies.
- Maintain backward compatibility for all existing positional and keyword arguments in exception constructors.
- Ensure all strings intended for the user are wrapped in `_()` for translation.
- Do not modify `FileError` as it inherits from `ClickException` and already uses the `hint` parameter name for its primary message.

## Where to look
- `src/click/exceptions.py`: Update the `UsageError` class and all its subclasses listed in the requirements.
