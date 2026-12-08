class FormatError(ValueError):
    """Invalid persisted WaveVault content."""


class ClosedView(RuntimeError):
    """An operation was attempted on a released reading."""
