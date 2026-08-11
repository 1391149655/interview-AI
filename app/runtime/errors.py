class ToolFailure(Exception):
    """A classified failure raised by an internal managed tool."""

    def __init__(self, message: str, *, error_type: str = "business_error"):
        super().__init__(message)
        self.error_type = error_type
