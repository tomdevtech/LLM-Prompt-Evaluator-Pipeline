"""Finds implementations by the name that is used in the config."""

from collections.abc import Callable
from importlib import import_module
from pkgutil import iter_modules


class Registry:
    """All implementations of one interface. A new one only needs its own class with `@registry.register("name")`."""

    def __init__(self, what: str, package: str):
        """Set where the implementations are.

        Args:
            what: What is registered, for error messages, e.g. `platform`.
            package: The package with the implementations. All of its files are loaded when a name is needed.
        """
        self.what = what
        self.package = package
        self._classes: dict[str, type] = {}

    def register(self, name: str) -> Callable[[type], type]:
        """Make a class available under a name. Used as a decorator.

        Args:
            name: The name for the config.

        Returns:
            The decorator. It also sets `name` on the class.
        """

        def add(cls: type) -> type:
            """Remember the class."""
            if name in self._classes:
                raise ValueError(f"{self.what} '{name}' exists twice")
            self._classes[name] = cls
            cls.name = name
            return cls

        return add

    @property
    def names(self) -> list[str]:
        """All registered names."""
        for module in iter_modules(import_module(self.package).__path__):
            import_module(f"{self.package}.{module.name}")
        return sorted(self._classes)

    def get(self, name: str) -> type:
        """Find a class.

        Args:
            name: The name from the config.

        Returns:
            The registered class.

        Raises:
            ValueError: If nothing is registered under this name.
        """
        if name not in self.names:
            raise ValueError(f"unknown {self.what} '{name}', allowed are {self.names}")
        return self._classes[name]
