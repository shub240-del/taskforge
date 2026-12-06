from __future__ import annotations

from contextlib import contextmanager
import pytest
import click
from click.testing import CliRunner


def test_call_on_success_decorator():
    """R1, R2: call_on_success exists on Context and returns the passed function."""
    cmd = click.Command("dummy")
    ctx = click.Context(cmd)

    def hook():
        return 42

    returned = ctx.call_on_success(hook)
    assert returned is hook


def test_call_on_success_runs_on_normal_completion():
    """R3: Registered success callbacks execute on normal command completion."""
    called = []

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.call_on_success(lambda: called.append("executed"))

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert called == ["executed"]


def test_skip_on_exception():
    """R4: Success callbacks are skipped if an unhandled exception occurs."""
    called = []

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.call_on_success(lambda: called.append("executed"))
        raise RuntimeError("command failed")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code != 0
    assert isinstance(result.exception, RuntimeError)
    assert called == []


def test_skip_on_abort():
    """R4: Success callbacks are skipped when click.Abort is raised."""
    called = []

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.call_on_success(lambda: called.append("executed"))
        raise click.Abort()

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code != 0
    assert called == []


def test_skip_on_direct_click_exit():
    """R4: Success callbacks are skipped when click.Exit is directly raised."""
    called = []

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.call_on_success(lambda: called.append("executed"))
        raise click.Exit(1)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert called == []


def test_executed_on_ctx_exit():
    """R5: Success callbacks execute during Context.exit()."""
    called = []

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.call_on_success(lambda: called.append("executed"))
        ctx.exit(0)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert called == ["executed"]


def test_execution_order_fifo():
    """R6: Success callbacks execute in First-In, First-Out order."""
    order = []

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.call_on_success(lambda: order.append(1))
        ctx.call_on_success(lambda: order.append(2))
        ctx.call_on_success(lambda: order.append(3))

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert order == [1, 2, 3]


def test_execution_order_before_close_callbacks_and_resources():
    """R7: Success callbacks execute before call_on_close and before with_resource exits."""
    events = []

    @contextmanager
    def sample_resource():
        events.append("resource_enter")
        try:
            yield
        finally:
            events.append("resource_exit")

    cmd = click.Command("dummy")
    ctx = click.Context(cmd)
    with ctx:
        ctx.with_resource(sample_resource())
        ctx.call_on_close(lambda: events.append("call_on_close"))
        ctx.call_on_success(lambda: events.append("call_on_success"))

    assert events == [
        "resource_enter",
        "call_on_success",
        "call_on_close",
        "resource_exit",
    ]


def test_exception_in_callback_stops_queue():
    """R8: Exception in a success callback stops subsequent callbacks and propagates."""
    events = []

    def hook1():
        events.append("hook1")
        raise RuntimeError("Hook Error")

    def hook2():
        events.append("hook2")

    cmd = click.Command("dummy")
    ctx = click.Context(cmd)
    with pytest.raises(RuntimeError, match="Hook Error"):
        with ctx:
            ctx.call_on_success(hook1)
            ctx.call_on_success(hook2)

    assert events == ["hook1"]


def test_callbacks_cleared_after_execution():
    """R9: Success callbacks are cleared and not re-executed on repeated close()."""
    called = []
    cmd = click.Command("dummy")
    ctx = click.Context(cmd)
    ctx.call_on_success(lambda: called.append(1))

    ctx.close()
    assert called == [1]

    ctx.close()
    assert called == [1]


def test_callbacks_cleared_after_skip_on_error():
    """R9: Success callbacks cleared even when skipped, not run on subsequent close()."""
    called = []
    cmd = click.Command("dummy")
    ctx = click.Context(cmd)

    with pytest.raises(ValueError):
        with ctx:
            ctx.call_on_success(lambda: called.append(1))
            raise ValueError("error in context")

    assert called == []
    ctx.close()
    assert called == []


def test_context_init_allows_success_callbacks():
    """R10: Context.__init__ initializes internal storage allowing callback registration."""
    cmd = click.Command("dummy")
    ctx = click.Context(cmd)

    called = []
    ctx.call_on_success(lambda: called.append("registered"))
    ctx.close()
    assert called == ["registered"]
