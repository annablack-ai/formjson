"""转换失败时给调用方一个稳定的错误码。"""


class ConvertError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)
