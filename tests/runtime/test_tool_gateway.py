from app.runtime.errors import ToolFailure


def test_gateway_retries_transient_failure_and_returns_attempt_count():
    from app.runtime.tool_gateway import ToolGateway

    attempts = 0

    def flaky_tool(value: str) -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise ToolFailure("temporary", error_type="transient")
        return value.upper()

    result = ToolGateway().call(flaky_tool, "ok", max_retries=2)

    assert result.status == "success"
    assert result.value == "OK"
    assert result.attempts == 2


def test_gateway_does_not_retry_permanent_failure():
    from app.runtime.tool_gateway import ToolGateway

    attempts = 0

    def invalid_tool() -> str:
        nonlocal attempts
        attempts += 1
        raise ToolFailure("invalid", error_type="business_error")

    result = ToolGateway().call(invalid_tool, max_retries=3)

    assert result.status == "failed"
    assert result.error_type == "business_error"
    assert result.attempts == 1
    assert attempts == 1
