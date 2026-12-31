# Nexus Data Hive maintenance

Keep the integration under `custom_components/nexus_data_hive`. Preserve entity IDs, user configuration, supported migrations and all copyright notices. Use MIT for original code here and in future projects. Preserve third-party terms and distribute LICENSE with the ZIP.

## Before a commit

Work from current main. Keep unrelated user changes. Update the setup and troubleshooting guides when behaviour changes. Use simulated or redacted examples. Do not commit credentials, real network data or private recordings.

Maintain the square symbol and both editable wordmarks in the component brand folder and docs/branding respectively. Export the light and dark PNGs at both resolutions. Stage new files before running the package check.

```bash
python tools/package.py
python -B -m unittest discover -s tests -v
```

Check discovery and reauthentication with a simulated HiLink device. Preserve the nexus_data_hive domain. Never commit router credentials or real client records.

## Publishing

Use semantic versioning. Read the installed version from the manifest. For an authorised release update all version references together, write `releases/vX.Y.Z.md` with changes, compatibility, upgrade and rollback steps, and check the README links. Merge the tested change into main. Ordinary documentation changes must not bump the version.

The release workflow checks the integration, publishes the validated commit and downloads the files for comparison. Verify the tag, release URL, installation ZIP and checksum. Confirm installation and upgrade on a test instance when available. Report any unverified steps. Use manual dispatch only with the matching tag on main. Do not move an existing tag or overwrite a published asset.
