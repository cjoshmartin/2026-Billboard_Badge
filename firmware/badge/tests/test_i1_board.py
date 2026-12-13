"""I1: the board runner's snippets compile (the checks themselves run on the badge)."""

import i1_board as B


def test_snippets_compile():
    for code in (B.SLEEP_CODE % {"button": True, "secs": 60, "mark": "m", "msg": "x"},
                 B.USERA_CODE % {"mark": "m", "msg": "x"}, B.USERA_RELEASE,
                 B.WAKE_CODE % {"mark": "m", "msg": "x"}, B.BADPSK_CODE % {"n": 1}, B.GOODPSK_CODE,
                 B.WDT_CODE % {"mark": "m"}, B.TAIL_CODE % {"msg": "x"}):
        compile(code, "snippet", "exec")
