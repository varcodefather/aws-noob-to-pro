#!/usr/bin/env python3
"""Small offline matcher for the operators used in this lab; not AWS-compatible."""
import fnmatch


def matches(pattern, event):
    """Match exact values, nested fields, wildcard, prefix, suffix, anything-but."""
    if not isinstance(pattern, dict) or not isinstance(event, dict):
        return False
    for key, condition in pattern.items():
        if key == "$or":
            if not isinstance(condition, list) or not any(matches(branch, event) for branch in condition):
                return False
            continue
        if key not in event:
            return False
        value = event[key]
        if isinstance(condition, dict):
            if not matches(condition, value):
                return False
        elif not isinstance(condition, list) or not any(_value_matches(test, value) for test in condition):
            return False
    return True


def _value_matches(test, value):
    if not isinstance(test, dict):
        return type(test) is type(value) and test == value
    if not isinstance(value, str) or len(test) != 1:
        return False
    operator, operand = next(iter(test.items()))
    if operator == "wildcard":
        return fnmatch.fnmatchcase(value, operand)
    if operator == "prefix":
        return value.startswith(operand)
    if operator == "suffix":
        return value.endswith(operand)
    if operator == "anything-but":
        if isinstance(operand, dict) and "prefix" in operand:
            return not value.startswith(operand["prefix"])
        if isinstance(operand, dict) and "suffix" in operand:
            return not value.endswith(operand["suffix"])
        return value != operand
    return False
