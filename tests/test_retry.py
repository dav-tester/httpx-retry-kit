import unittest

from httpx_retry_kit import RetryPolicy, retry_after_seconds, retry_call


class FakeResponse:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}


class Recorder:
    def __init__(self):
        self.waited = []

    def __call__(self, seconds):
        self.waited.append(seconds)


class RetryPolicyTests(unittest.TestCase):
    def test_delay_grows_and_is_capped(self):
        policy = RetryPolicy(backoff=1, max_backoff=4, jitter=False)
        self.assertEqual(policy.delay_for(1), 1)
        self.assertEqual(policy.delay_for(2), 2)
        self.assertEqual(policy.delay_for(3), 4)
        self.assertEqual(policy.delay_for(9), 4)

    def test_jitter_stays_within_half_of_the_backoff(self):
        policy = RetryPolicy(backoff=2, max_backoff=8, jitter=True)
        for _ in range(50):
            delay = policy.delay_for(1)
            self.assertGreaterEqual(delay, 1)
            self.assertLessEqual(delay, 2)

    def test_should_retry_on_status_and_error(self):
        policy = RetryPolicy()
        self.assertTrue(policy.should_retry(FakeResponse(503), None))
        self.assertFalse(policy.should_retry(FakeResponse(400), None))
        self.assertTrue(policy.should_retry(None, ValueError("x")))

    def test_custom_statuses(self):
        policy = RetryPolicy(retry_statuses=(418,))
        self.assertTrue(policy.should_retry(FakeResponse(418), None))
        self.assertFalse(policy.should_retry(FakeResponse(503), None))


class RetryCallTests(unittest.TestCase):
    def test_retries_until_success(self):
        sleeper = Recorder()
        policy = RetryPolicy(attempts=3, backoff=0, jitter=False, sleep=sleeper)
        calls = []

        def fn():
            calls.append(1)
            return FakeResponse(200 if len(calls) > 2 else 503)

        res = retry_call(fn, policy=policy)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(calls), 3)
        self.assertEqual(len(sleeper.waited), 2)

    def test_returns_the_last_response_when_exhausted(self):
        policy = RetryPolicy(attempts=2, backoff=0, jitter=False, sleep=Recorder())
        calls = []

        def fn():
            calls.append(1)
            return FakeResponse(500)

        res = retry_call(fn, policy=policy)
        self.assertEqual(res.status_code, 500)
        self.assertEqual(len(calls), 3)

    def test_does_not_retry_a_good_response(self):
        policy = RetryPolicy(attempts=5, backoff=0, jitter=False, sleep=Recorder())
        calls = []

        def fn():
            calls.append(1)
            return FakeResponse(200)

        retry_call(fn, policy=policy)
        self.assertEqual(len(calls), 1)

    def test_reraises_the_last_error(self):
        policy = RetryPolicy(attempts=2, backoff=0, jitter=False, sleep=Recorder())
        calls = []

        def fn():
            calls.append(1)
            raise RuntimeError("boom %d" % len(calls))

        with self.assertRaises(RuntimeError) as ctx:
            retry_call(fn, policy=policy)
        self.assertIn("boom 3", str(ctx.exception))
        self.assertEqual(len(calls), 3)

    def test_honours_retry_after(self):
        sleeper = Recorder()
        policy = RetryPolicy(attempts=1, backoff=0, jitter=False, sleep=sleeper)
        calls = []

        def fn():
            calls.append(1)
            return FakeResponse(429, {"retry-after": "2"})

        retry_call(fn, policy=policy)
        self.assertEqual(sleeper.waited, [2.0])

    def test_arguments_are_forwarded(self):
        policy = RetryPolicy(attempts=1, backoff=0, jitter=False, sleep=Recorder())
        seen = {}

        def fn(a, b=None):
            seen["a"] = a
            seen["b"] = b
            return FakeResponse(200)

        retry_call(fn, 1, policy=policy, b=2)
        self.assertEqual(seen, {"a": 1, "b": 2})


class RetryAfterTests(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(retry_after_seconds(FakeResponse(429, {"retry-after": "5"})), 5.0)

    def test_missing_header(self):
        self.assertIsNone(retry_after_seconds(FakeResponse(429)))

    def test_no_response(self):
        self.assertIsNone(retry_after_seconds(None))

    def test_unparsable(self):
        self.assertIsNone(retry_after_seconds(FakeResponse(429, {"retry-after": "soon"})))


if __name__ == "__main__":
    unittest.main()
