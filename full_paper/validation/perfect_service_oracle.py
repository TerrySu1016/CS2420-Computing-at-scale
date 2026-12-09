"""An optimistic execution sensitivity, never an implementable packed layout."""
import copy
from hardware.generation_cost_core import profile
from validation.main_endpoint_cost import frozen_cost_rows


def perfect_service_layout(layout):
    """Grant independent free input selection at every PE.

    Keep packed column/row counts and all common operators. A packed tile
    receives one already-selected value per column per clock, even when its
    rows need different values. No selector or group-map preload is charged.
    This intentionally breaks ordinary broadcast semantics: do not execute
    this synthetic layout as a graph or report its cost as measured hardware.
    """
    result = copy.deepcopy(layout)
    transformed = []
    for op in layout['ops']:
        if any(c['mapped'] or any(a != 1 for a in c['arities']) for c in op['chunks']):
            columns = sum(len(c['arities']) for c in op['chunks'])
            assert 0 < columns <= op['n']
            transformed.append(profile(op['key'], op['m'], columns))
        else:
            transformed.append(copy.deepcopy(op))
    result['ops'] = transformed
    result['synthetic_free_selection_oracle'] = True
    return result


def perfect_service_rows(layout, *, model_folder, contract, catalog):
    """Also grant the packed endpoint the frozen selector-free macro area."""
    rows = frozen_cost_rows(perfect_service_layout(layout), model_folder=model_folder,
                            platform='direct', contract=contract, catalog=catalog)
    for row in rows:
        row.update(platform='synthetic_free_selection_oracle',
                   empirical_implementation=False,
                   interpretation='Free row-dependent gather and selection; direct macro area; same packed tiles and retained heads.')
    return rows
