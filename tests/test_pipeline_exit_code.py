"""refresh_all.py's exit code tells CI whether the run's data is safe to commit.

0 = all steps passed; 1 = a fetch/compute step failed (don't commit);
2 = only visualization/export steps failed (commit the data, still flag the run).
"""
from refresh_all import pipeline_exit_code

CORE = [('Fetch Schedule', True), ('RAPM Ratings', True)]


def test_all_passed_exits_0():
    assert pipeline_exit_code(CORE + [('RAPM Charts', True)], n_core=2) == 0


def test_viz_failure_only_exits_2():
    # Issue #3: a NameError in visualize_rapm.py blocked the data commit for two weeks.
    assert pipeline_exit_code(CORE + [('RAPM Charts', False)], n_core=2) == 2


def test_core_failure_exits_1():
    results = [('Fetch Schedule', False), ('RAPM Ratings', True), ('RAPM Charts', True)]
    assert pipeline_exit_code(results, n_core=2) == 1


def test_core_failure_wins_over_viz_failure():
    results = [('Fetch Schedule', True), ('RAPM Ratings', False), ('RAPM Charts', False)]
    assert pipeline_exit_code(results, n_core=2) == 1


def test_viz_only_run_has_no_core_steps():
    assert pipeline_exit_code([('RAPM Charts', False)], n_core=0) == 2
