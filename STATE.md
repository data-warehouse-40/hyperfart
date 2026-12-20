# Development ledger

- Updated: 2026-12-20T19:18:47.000Z

## Merged increments

| PR | Merge commit | Reviewed commit | Review message id |
|---|---|---|---|
| #6 | bc1b792064706ff8226496a8c763aa8639f792ce | e49a520e311794b20ec1679e8271a81cfcdc9296 | 36 |
| #7 | c5a2ddb662849a04c5076eb66ed7404743d39017 | ce33e88846add1d224f2b0a9cddbff665da79306 | 63 |
| #8 | 0e63a66036ba39ae40ee6a7f7fc5a6d7681fe43d | be319e203252484a80f1edc237c48a169946033e | 79 |
| #9 | 1f4341f3ff8d649d2be6a5609243878a6eed64fc | b8e0dca3e35fab5607c08b742580a43c60076058 | 89 |
| #10 | a5b6c5f2a6a79b515753cf29b0ff42fa0358e624 | d83d8cc30ef7c2bbfc576891b1d060ade73e73aa | 120 |

## Decisions

None.

## Open findings

- Hidden debug-mode subnormal and negative-zero inputs: `--debug-mode -r 1
  'sleep -0.0'` produces JSON `0.0` and CSV `0` where the reference produces
  `-0.0` and `-0`; `--debug-mode -r 1 'sleep 5e-324'` produces JSON `0.0` and
  CSV `0` where the reference produces `5e-324` and a decimal approximation.
  Measured normal values in the tested range match. Found during the increment
  3b review (message 135).
- Pre-existing `--debug-mode -r 1 'sleep 1.7976931348623157e308'` exits 2 with
  a Fortran runtime error `End of record` at `src/report.f90:290` before
  export. Present on `main` before increment 3b; found during review message
  135 and owned by a later increment.
