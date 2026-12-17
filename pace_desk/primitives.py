"""Shared strict JSON, text and numeric checks."""
import json


class Failure(Exception):
    pass


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError("non-finite JSON constant")


def loads(value):
    return json.loads(value, object_pairs_hook=unique, parse_constant=invalid_constant)


def dumps(value, **kwargs):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, **kwargs)


def is_number(value):
    return type(value) in (int, float) and abs(value) <= 1e100


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def messages(system, data):
    return [{"role": "system", "content": system}, {"role": "user", "content": dumps(data)}]
