class WsnSimError(Exception):
    pass


class ConfigError(WsnSimError):
    pass


class FieldFormatError(WsnSimError):
    pass


class GeneratorError(WsnSimError):
    pass


class RouterError(WsnSimError):
    pass
