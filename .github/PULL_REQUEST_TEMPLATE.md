## What changed?
<!-- One or two sentences, then bullets. -->
-

## Related task
<!-- Task ID and issue, e.g. Closes #12 (M2-05) -->

## Target branch check
- [ ] This PR targets `develop` (or `main` only for a release PR from `develop`)

## How was it tested?
- [ ] Backend tests pass (`cd backend && pytest`)
- [ ] Frontend builds (`cd frontend && npm run build`)
- [ ] Checked manually (describe below)

<!-- What did you run or click? What did you see? -->

## Screenshots
Attach screenshots for UI changes. Use synthetic data only.

## Author checklist
- [ ] I read my own diff before requesting review
- [ ] Documentation updated if behaviour, setup or decisions changed
- [ ] `docs/DEVELOPMENT_LOG.md` updated if this is a meaningful milestone

## Reviewer checklist
- [ ] No secrets, passwords or database credentials
- [ ] No real student personal data (names, USNs, marks)
- [ ] Calculation assumptions are documented and not presented as faculty-approved unless they are
- [ ] Errors and bad input are handled and not silently dropped
- [ ] Reviewed by the other developer, with at least one substantive comment
