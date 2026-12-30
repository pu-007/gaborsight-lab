"""Shared independent expectations for Lab's derived contrast sensitivity.

The Lab calls `photometry.contrast_sensitivity`; these helpers independently
check the exported JSON/CSV fields and their explicit applicability/missing
reasons. They never import Lab or Science.
"""
import math

CONTRAST_COLUMNS = [
    'contrast_sensitivity', 'contrast_sensitivity_unit',
    'contrast_sensitivity_source', 'contrast_sensitivity_reason',
]


def applicable(kind, protocol):
    if kind == 'single':
        return True
    return kind == 'triplet' and protocol in (
        'triplet_unflanked_control_2ifc',
        'triplet_unflanked_control_2ifc_full_v1',
    )


def expected(kind, protocol, threshold, version='0.6.0'):
    source = (
        f'pu-007/gaborsight-science@{version}/'
        'photometry.contrast_sensitivity'
    )
    unit = 'contrast_sensitivity'
    if not applicable(kind, protocol):
        return {
            'contrast_sensitivity': None,
            'contrast_sensitivity_unit': unit,
            'contrast_sensitivity_source': source,
            'contrast_sensitivity_reason': 'not_applicable_protocol',
        }
    if threshold is None:
        return {
            'contrast_sensitivity': None,
            'contrast_sensitivity_unit': unit,
            'contrast_sensitivity_source': source,
            'contrast_sensitivity_reason': 'threshold_missing',
        }
    value = float(threshold)
    if not math.isfinite(value) or value <= 0 or value > 1:
        return {
            'contrast_sensitivity': None,
            'contrast_sensitivity_unit': unit,
            'contrast_sensitivity_source': source,
            'contrast_sensitivity_reason': 'invalid_threshold',
        }
    sensitivity = 1.0 / value
    if not math.isfinite(sensitivity):
        return {
            'contrast_sensitivity': None,
            'contrast_sensitivity_unit': unit,
            'contrast_sensitivity_source': source,
            'contrast_sensitivity_reason': 'out_of_range',
        }
    return {
        'contrast_sensitivity': sensitivity,
        'contrast_sensitivity_unit': unit,
        'contrast_sensitivity_source': source,
        'contrast_sensitivity_reason': 'estimated',
    }


def close(a, b, tol=2e-12):
    if a is None or b is None:
        return a is b
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return math.isfinite(float(a)) and math.isfinite(float(b)) and \
        abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))


def assert_result(result, kind, protocol, version='0.6.0'):
    expected_fields = expected(kind, protocol, result.get('threshold'), version)
    for key, value in expected_fields.items():
        actual = result.get(key, '<missing>')
        if key == 'contrast_sensitivity':
            assert close(actual, value), (key, actual, value)
        else:
            assert actual == value, (key, actual, value)


def assert_csv_row(row, kind, protocol, threshold, version='0.6.0'):
    expected_fields = expected(kind, protocol, threshold, version)
    for key in CONTRAST_COLUMNS:
        value = expected_fields[key]
        actual = row.get(key)
        assert actual is not None, f'missing CSV column {key}'
        if key == 'contrast_sensitivity':
            if value is None:
                assert actual == '', (key, actual)
            else:
                assert actual != '' and close(actual, value), (key, actual, value)
        else:
            assert actual == value, (key, actual, value)
