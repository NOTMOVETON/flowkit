"""Stable application errors shared by the runtime and its command interfaces."""


class FlowError(Exception):
    def __init__(self, code: str, message: str, **details: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self) -> dict:
        return {**self.details, 'code': self.code, 'message': self.message}
