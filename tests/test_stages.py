import unittest

from stages import StageError, stage


class StageTest(unittest.TestCase):
    def test_names_the_stage_and_keeps_the_cause(self):
        cause = OSError('ffmpeg missing')
        with self.assertRaises(StageError) as raised, stage('convert'):
            raise cause
        self.assertEqual(raised.exception.stage, 'convert')
        self.assertEqual(str(raised.exception), 'failed at convert')
        self.assertIs(raised.exception.__cause__, cause)

    def test_lets_a_value_through(self):
        with stage('download'):
            value = 42
        self.assertEqual(value, 42)


if __name__ == '__main__':
    unittest.main()
