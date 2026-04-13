import pytest

from app.services.cash_outs.equal_split import EqualSplit
from app.services.cash_outs.custom_split import CustomSplit
from app.services.cash_outs.percentage_split import PercentageSplit


class TestEqualSplit:
    def test_equal_split_5_people_500k(self):
        """Equal split of 500,000 among 5 people."""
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
        """500k split among 3 people - remainder goes to first participant."""
        strategy = EqualSplit()
        participant_ids = ["1", "2", "3"]
        result = strategy.calculate(500000, participant_ids)
        assert result == {
            "1": 166667,
            "2": 166667,
            "3": 166666,
        }

    def test_equal_split_single_person(self):
        """Single participant gets the full amount."""
        strategy = EqualSplit()
        participant_ids = ["1"]
        result = strategy.calculate(100000, participant_ids)
        assert result == {"1": 100000}


class TestCustomSplit:
    def test_custom_split_validates_total(self):
        """Custom split with valid total amounts."""
        strategy = CustomSplit()
        participant_ids = ["1", "2", "3"]
        config = {"amounts": {"1": 100000, "2": 200000, "3": 200000}}
        result = strategy.calculate(500000, participant_ids, config)
        assert result == {
            "1": 100000,
            "2": 200000,
            "3": 200000,
        }

    def test_custom_split_invalid_total_raises_value_error(self):
        """Custom split with amounts not summing to total raises ValueError."""
        strategy = CustomSplit()
        participant_ids = ["1", "2", "3"]
        config = {"amounts": {"1": 100000, "2": 100000, "3": 100000}}
        with pytest.raises(ValueError, match="Custom split amounts must sum to total"):
            strategy.calculate(500000, participant_ids, config)

    def test_custom_split_missing_participant_defaults_to_zero(self):
        """Participant not in config gets zero share."""
        strategy = CustomSplit()
        participant_ids = ["1", "2", "3"]
        config = {"amounts": {"1": 300000, "2": 200000}}
        result = strategy.calculate(500000, participant_ids, config)
        assert result == {
            "1": 300000,
            "2": 200000,
            "3": 0,
        }


class TestPercentageSplit:
    def test_percentage_split_basic_case(self):
        """Percentage split with valid percentages."""
        strategy = PercentageSplit()
        participant_ids = ["1", "2", "3", "4"]
        config = {"percentages": {"1": 25, "2": 25, "3": 25, "4": 25}}
        result = strategy.calculate(400000, participant_ids, config)
        assert result == {
            "1": 100000,
            "2": 100000,
            "3": 100000,
            "4": 100000,
        }

    def test_percentage_split_not_100_raises_value_error(self):
        """Percentage split with percentages not summing to 100 raises ValueError."""
        strategy = PercentageSplit()
        participant_ids = ["1", "2", "3"]
        config = {"percentages": {"1": 50, "2": 30, "3": 10}}
        with pytest.raises(ValueError, match="Percentages must sum to 100"):
            strategy.calculate(500000, participant_ids, config)

    def test_percentage_split_rounding(self):
        """Percentage split rounds to nearest integer."""
        strategy = PercentageSplit()
        participant_ids = ["1", "2", "3"]
        config = {"percentages": {"1": 33, "2": 33, "3": 34}}
        result = strategy.calculate(100000, participant_ids, config)
        assert result == {
            "1": 33000,
            "2": 33000,
            "3": 34000,
        }

    def test_percentage_split_missing_participant_defaults_to_zero(self):
        """Participant not in config gets zero share."""
        strategy = PercentageSplit()
        participant_ids = ["1", "2", "3"]
        config = {"percentages": {"1": 50, "2": 50}}
        result = strategy.calculate(400000, participant_ids, config)
        assert result == {
            "1": 200000,
            "2": 200000,
            "3": 0,
        }
