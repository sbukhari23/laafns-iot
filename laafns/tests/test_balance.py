"""Energy balance, Assignment 1 section 2.2: 100 - 84 - 4 = 12 kWh."""
import numpy as np
import pytest

from data import AreaData


def test_worked_example_unaccounted_energy():
    area = AreaData(area_id=0, true_hh=np.array([[84.0]]), meter=np.array([[50.0], [34.0]]),
                    transformer=np.array([100.0]), loss_est=np.array([4.0]), label=np.array([False]))
    assert area.unaccounted == pytest.approx([12.0])
