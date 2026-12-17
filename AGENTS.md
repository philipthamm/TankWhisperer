# Repository instructions

Write all repository content in English, including errors, tests, documentation and commit messages.

Use a short-lived feature branch and a pull request targeting main. Inspect CI and fix failures on that branch. Request native squash auto-merge only when authorized and verify the resulting merge state on GitHub. Avoid direct pushes to protected main, disabling required checks, weakening tests to pass CI or bypassing branch protection.

Keep the application independent of cloud services and keep ARMv6 hardware qualification separate from mock CI.
