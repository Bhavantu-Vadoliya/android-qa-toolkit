# Public preview release gate

## Local checks
- [ ] Review exact publication bundle and scan for credentials or private code.
- [ ] Run automated tests and synthetic demo from a clean source checkout.
- [ ] Execute portable CLI outside the repository.
- [ ] Confirm documentation explicitly distinguishes simulated and physical results.

## Owner decisions required
- [ ] Approve repository name and account.
- [ ] Confirm ownership and permission to publish all included source.
- [ ] Select and install an open-source license (e.g. MIT or Apache-2.0).
- [ ] Approve public visibility and initial upload.
- [ ] Run or explicitly authorize a real-device validation session on a test app.

## After publication
- [ ] Check GitHub Actions results; fix actual failures.
- [ ] Enable appropriate issue and private vulnerability reporting options.
- [ ] Release as a preview, with real-device validation status stated honestly.
- [ ] Collect actual feedback from willing testers and correct defects.

Publish no private sprint notes, credentials, app binaries, reports from real
devices or employer/client source code. Use genuine adoption evidence only.
