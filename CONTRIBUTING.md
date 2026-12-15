## We'd love to collaborate with you!

We've developed these configuration files for use in Resistbot, but we
hope they are useful for other civil advocacy projects. Let us know how
you use them! Feel free to send pull requests with improvements or new
configs for other public officials!

## Public domain

The project is in the public domain within the United States, and copyright and related rights in the work worldwide are waived through the [CC0 1.0 Universal public domain dedication][CC0].

All contributions to this project will be released under the CC0 dedication. By submitting a pull request, you are agreeing to comply with this waiver of copyright interest.

[CC0]: http://creativecommons.org/publicdomain/zero/1.0/

## Checking your changes

Every pull request runs a quick check of all configs (a second or two). To run it
yourself first:

```sh
pip install pyyaml
python3 scripts/check_configs.py               # every config
python3 scripts/check_configs.py states/CA/*.yaml  # just some
```

It catches YAML errors and repeated keys, unknown step types, steps missing a
required key, `$VARIABLES` the form runner doesn't fill in (such as typos), and
`congress/` file names that aren't bioguide IDs. It doesn't load any web pages, so
it can't tell whether a form still matches its config.
