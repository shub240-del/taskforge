# Add assertion helpers to testing.Result

## Background
Testing Click CLIs often involves repetitive boilerplate to verify exit codes and output content. Adding built-in assertion methods to the `Result` class will make tests more expressive, readable, and provide better debugging information when assertions fail.

## Requirements

**R1.** The `Result` class in `src/click/testing.py` MUST implement a new method `assert_exit_code(self, code: int) -> None`.

**R2.** `assert_exit_code` MUST compare `self.exit_code` with the provided `code`. If they are not equal, it MUST raise an `AssertionError`.

**R3.** The `AssertionError` raised by `assert_exit_code` MUST have a message containing the expected code, the actual code, and the captured stderr. The message MUST follow this format: `Exit code {actual} != {expected}. Stderr:\n{stderr}`.

**R4.** The `Result` class in `src/click/testing.py` MUST implement a new method `assert_output_contains(self, text: str, count: int = 1) -> None`.

**R5.** `assert_output_contains` MUST check how many times the substring `text` appears in `self.output`. If the actual count does not match the `count` parameter, it MUST raise an `AssertionError`.

**R6.** The `AssertionError` raised by `assert_output_contains` MUST have a message containing the searched text, the expected count, the actual count, and the full captured output. The message MUST follow this format: `'{text}' found {actual} times (expected {expected}). Output:\n{output}`.

**R7.** If the `count` argument passed to `assert_output_contains` is less than 1, the method MUST raise a `ValueError` with the exact message: `count must be >= 1`.

**R8.** Both methods MUST be public and included in the `Result` class definition.

## Examples

### Example 1: Successful assertions
```python
# result is a click.testing.Result
result.assert_exit_code(0)
result.assert_output_contains("Hello World")
result.assert_output_contains("item", count=3)
```

### Example 2: Failed exit code
```python
# result.exit_code is 1, result.stderr is "Error: missing arg"
result.assert_exit_code(0)
# Raises AssertionError: Exit code 1 != 0. Stderr:
# Error: missing arg
```

### Example 3: Failed output count
```python
# result.output is "apple apple"
result.assert_output_contains("apple", count=3)
# Raises AssertionError: 'apple' found 2 times (expected 3). Output:
# apple apple
```

## Constraints
- No new dependencies are allowed.
- Existing behavior of `Result` and `CliRunner` must remain unchanged.
- The public API of `Result` must remain backward compatible.
- Do not modify `src/click/__init__.py` unless necessary for exports (though `Result` is already available via `testing`).

## Where to look
- `src/click/testing.py`: This is the only file that should be modified to add methods to the `Result` class.
