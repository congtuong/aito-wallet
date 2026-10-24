from courtpay.services.cash_outs.equal_split import EqualSplit


class TestEqualSplit:
    def test_equal_split_5_people_500k(self):
        strategy = EqualSplit()
        participant_ids = ["1", "2", "3", "4", "5"]

        result = strategy.calculate(500000, participant_ids)

        assert result == {
            "1": 100000,
            "2": 100000,
            "3": 100000,
            "4": 100000,
            "5": 100000,
        }

    def test_equal_split_remainder_goes_to_first(self):
        strategy = EqualSplit()
        participant_ids = ["1", "2", "3"]

        result = strategy.calculate(500000, participant_ids)

        assert result == {
            "1": 166667,
            "2": 166667,
            "3": 166666,
        }

    def test_equal_split_single_person(self):
        strategy = EqualSplit()

        result = strategy.calculate(100000, ["1"])

        assert result == {"1": 100000}
