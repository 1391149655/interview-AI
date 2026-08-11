import pytest


def test_reliable_call_retries_transient_error():
    from app.runtime.errors import ToolFailure
    from app.runtime.reliability import reliable_call

    attempts = 0

    def operation():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ToolFailure("temporary", error_type="transient")
        return "ok"

    assert reliable_call(operation, max_retries=2) == "ok"
    assert attempts == 3


def test_reliable_call_does_not_retry_permanent_error():
    from app.runtime.errors import ToolFailure
    from app.runtime.reliability import reliable_call

    attempts = 0

    def operation():
        nonlocal attempts
        attempts += 1
        raise ToolFailure("bad input", error_type="business_error")

    with pytest.raises(ToolFailure):
        reliable_call(operation, max_retries=3)
    assert attempts == 1
