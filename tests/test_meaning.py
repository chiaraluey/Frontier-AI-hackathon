from realdata.grader import PROBLEMS
from run_design import MEANING


def test_prediction_menu_covers_all_grader_problems():
    assert set(PROBLEMS) <= set(MEANING)
