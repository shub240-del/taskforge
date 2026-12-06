# Add call_on_success lifecycle hook to Context

## Background
Click currently provides `call_on_close` to register teardown logic, but this runs regardless of whether the command succeeded or failed. CLI authors often need a way to perform actions—such as committing a database transaction or sending a notification—only when the command completes successfully without any exceptions.

## Requirements

**R1.** `click.Context` MUST implement a public method `call_on_success(f: t.Callable[[], t.Any]) -> t.Callable[[], t.Any]`. This method MUST be available on the `Context` instance.

**R2.** The `call_on_success` method MUST return the passed function `f`, allowing it to be used as a decorator.

**R3.** Functions registered via `call_on_success` MUST be executed if and only if the context is closed while no exception is being handled (i.e., the `exc_type` passed to the context's internal closure mechanism is `None`).

**R4.** If the command callback or any logic within the context's scope raises an exception that propagates to the context's `__exit__` method, all registered success callbacks MUST be skipped. This includes `click.Abort`, `click.Exit`, and any other `Exception` or `BaseException`.

**R5.** Notwithstanding **R4**, since `Context.exit()` internally calls `Context.close()` before raising the `click.Exit` exception, success callbacks MUST be executed during a call to `Context.exit()`. This ensures that standard successful terminations of a Click application trigger the success hooks.

**R6.** Success callbacks MUST be executed in the order they were registered (First-In, First-Out).

**R7.** Success callbacks MUST be executed before the context's `ExitStack` is cleared. This ensures they run before `call_on_close` callbacks and before `with_resource` context managers are exited.

**R8.** If a success callback raises an exception, subsequent success callbacks in the queue MUST NOT be executed, and the exception MUST propagate, causing the context closure to be treated as a failure.

**R9.** Registered success callbacks MUST be cleared after they are executed (or after they are skipped due to an error) to ensure they are not executed multiple times if `Context.close()` is called repeatedly.

**R10.** The `Context` class MUST initialize an internal storage (e.g., `_success_callbacks`) for these functions in its `__init__` method.

## Examples

### Basic Success Hook
```python
@click.command()
@click.pass_context
def cli(ctx):
    ctx.call_on_success(lambda: print("Operation successful!"))
    # If the command returns normally, "Operation successful!" is printed during teardown.
```

### Skipping on Abort
```python
@click.command()
@click.pass_context
def cli(ctx):
    ctx.call_on_success(lambda: print("This will not print"))
    raise click.Abort()
```

### Execution Order
```python
@click.command()
@click.pass_context
def cli(ctx):
    ctx.call_on_success(lambda: print("First"))
    ctx.call_on_success(lambda: print("Second"))
    # Prints "First" then "Second" on success.
```

## Constraints
- No new dependencies.
- Existing behavior of `call_on_close` and `with_resource` must remain unchanged (they continue to run regardless of success/failure).
- The public API of `Context` must remain backward compatible.

## Where to look
- `src/click/core.py`: Modify the `Context` class, specifically `__init__`, `close`, and the internal exception handling logic used in `__exit__` (likely `_close_with_exception_info`).
