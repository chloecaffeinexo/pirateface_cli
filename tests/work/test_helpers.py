"""A leased file size that is not a whole number is refused the same way as a missing one."""

import unittest

from pirateface.work.errors import Oversize
from pirateface.work.runner.helpers import _job_size

JOB = {"repoId": "org/model", "files": [{"size": 5}]}


class JobSize(unittest.TestCase):
    def test_a_whole_number_is_totalled(self):
        self.assertEqual(_job_size(JOB, None), 5)

    def test_a_size_that_is_not_a_whole_number_is_refused(self):
        for bad in ("9", True, 5.0, float("nan"), float("inf"), None):
            job = {"repoId": "org/model", "files": [{"size": bad}]}
            with self.subTest(size=bad), self.assertRaises(Oversize):
                _job_size(job, None)

    def test_one_bad_size_refuses_the_whole_job(self):
        job = {"repoId": "org/model", "files": [{"size": 5}, {"size": 7}, {"size": "9"}]}
        with self.assertRaises(Oversize):
            _job_size(job, None)

    def test_the_cap_still_applies_to_a_good_total(self):
        job = {"repoId": "org/model", "files": [{"size": 5}, {"size": 7}]}
        self.assertEqual(_job_size(job, 20), 12)
        with self.assertRaises(Oversize):
            _job_size(job, 10)
