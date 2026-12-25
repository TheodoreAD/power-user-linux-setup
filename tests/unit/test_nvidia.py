"""Unit tests for tasks/nvidia.py. The driver is replaced by a number: the real one was changed and read back
by hand on Windows, since a test must not touch the settings of the PC it runs on.
"""

import ctypes
import sys

import pytest
from invoke import Exit, MockContext, Program

import tasks
from tasks import nvidia, setup, util


class Driver:
    def __init__(self, limit: int, obeys: bool = True):
        self.limit, self.obeys, self.writes = limit, obeys, list[int]()

    def write(self, fps: int) -> None:
        self.writes.append(fps)
        if self.obeys:
            self.limit = fps


@pytest.fixture
def use_driver(monkeypatch):
    def use(driver: Driver) -> Driver:
        monkeypatch.setattr(nvidia, "_read_limit", lambda: driver.limit)
        monkeypatch.setattr(nvidia, "_write_limit", driver.write)
        monkeypatch.setattr(util, "DRY_RUN", False)
        return driver

    return use


@pytest.mark.parametrize(("before", "fps", "writes"), [(0, 30, [30]), (30, 0, [0]), (30, 30, [])])
def test_the_limit_is_written_only_when_it_differs(use_driver, before: int, fps: int, writes: list[int]):
    driver = use_driver(Driver(before))
    nvidia.cap_frame_rate(MockContext(), fps=str(fps))
    assert (driver.writes, driver.limit) == (writes, fps)


@pytest.mark.parametrize("fps", [-1, 5, 1001, "fast"])
def test_a_limit_the_driver_does_not_offer_is_refused(use_driver, fps: int | str):
    driver = use_driver(Driver(0))
    with pytest.raises(Exit, match="20 to 1000"):
        nvidia.cap_frame_rate(MockContext(), fps=str(fps))
    assert driver.writes == []


def test_the_number_typed_on_the_command_line_arrives(use_driver):
    driver = use_driver(Driver(0))
    Program(namespace=tasks.namespace).run(["inv", "nvidia.cap-frame-rate", "--fps", "30"], exit=False)
    assert driver.limit == 30


def test_a_dry_run_changes_nothing(monkeypatch, use_driver):
    driver = use_driver(Driver(0))
    monkeypatch.setattr(util, "DRY_RUN", True)
    nvidia.cap_frame_rate(MockContext(), fps="30")
    assert driver.writes == []


def test_a_driver_that_ignores_the_change_is_an_error(use_driver):
    _ = use_driver(Driver(0, obeys=False))
    with pytest.raises(Exit, match="kept no limit"):
        nvidia.cap_frame_rate(MockContext(), fps="30")


def test_it_refuses_off_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(Exit, match="native Windows"):
        nvidia.cap_frame_rate(MockContext(), fps="30")


def test_the_setting_has_the_size_nvapi_expects():
    """The size is part of the version NVAPI checks, so a wrong layout is refused at run time only."""
    assert ctypes.sizeof(nvidia._Setting) == 12320


def test_setup_never_limits_frames():
    assert nvidia.cap_frame_rate not in {*setup.WINDOWS_PHASE, *setup.WINDOWS_ADMIN_PHASE}
