# Public verification

Public source preview verification on Windows, 22 December 2026:
- 39/39 synthetic CPU regression checks passed: `test_gem_age475`, `test_gem_nations474`, `test_gem_practice473`, `test_scout_result47`, `test_scout_critical471`, `test_scout_filter46`, `test_ability_compass46, test_datawatch49_public`.
- Python source files parsed successfully.
- Native WPF source compiled successfully with the existing classic build script. Known warnings remain for experimental async LAB routines and unused private test-hook fields.

Run the synthetic suite from `LEO-Coach-4.8.5-Klassik/Backend/Programm`:

```powershell
python -m unittest test_gem_age475 test_gem_nations474 test_gem_practice473 test_scout_result47 test_scout_critical471 test_scout_filter46 test_ability_compass46 test_datawatch49_public
```

The public source preview has not been validated with a fresh user's FM installation or its own launcher. Original private acceptance cases, strategy observations, and model answers were not distributed. Native fixture-based self-test functions explicitly report unavailable rather than incorrectly reporting success. This is not a claim that the language model is factually reliable or that self-learning has been demonstrated.
