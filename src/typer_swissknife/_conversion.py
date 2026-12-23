"""Convert the values of undeclared options with the annotation of `**kwargs`."""

import dataclasses
import functools
import inspect
from collections.abc import Callable
from types import UnionType
from typing import Annotated, Any, Final, Union, get_args, get_origin

from pydantic import PydanticSchemaGenerationError, TypeAdapter, ValidationError

_COLLECTIONS: Final = (list, set, frozenset, tuple)


def make_converter(annotation: Any) -> Callable[[list[str]], Any]:
    """Return a function that converts all values given for one option.

    Pydantic validates the values, as it does for declared parameters. Functions,
    dataclasses and classes Pydantic does not know are called with the last value.
    The converter raises `ValueError` with the message to show for an invalid value.
    """
    if annotation in (inspect.Parameter.empty, Any, str):
        return lambda values: values[-1]

    if (
        inspect.isroutine(annotation)
        or isinstance(annotation, functools.partial)
        or dataclasses.is_dataclass(annotation)
    ):
        return _calling(annotation)

    try:
        adapter = TypeAdapter(annotation)
    except PydanticSchemaGenerationError:
        return _calling(annotation)

    collects = _is_collection(annotation)

    def convert(values: list[str]) -> Any:
        try:
            return adapter.validate_python(values if collects else values[-1])
        except ValidationError as error:
            # A union reports one error per member.
            raise ValueError("; ".join(e["msg"] for e in error.errors())) from None

    return convert


def _calling(factory: Any) -> Callable[[list[str]], Any]:
    """Return a converter that calls `factory` with the last value."""

    def convert(values: list[str]) -> Any:
        try:
            return factory(values[-1])
        except (ValueError, TypeError):
            type_name = getattr(factory, "__name__", str(factory))
            msg = f"{values[-1]!r} is not a valid {type_name}."
            raise ValueError(msg) from None

    return convert


def _is_collection(annotation: Any) -> bool:
    """Return whether `annotation` is a list, set or tuple, also inside `Annotated` or a union."""
    origin = get_origin(annotation) or annotation

    if origin is Annotated:
        return _is_collection(get_args(annotation)[0])

    if origin in (Union, UnionType):
        return any(_is_collection(arg) for arg in get_args(annotation))

    return origin in _COLLECTIONS
