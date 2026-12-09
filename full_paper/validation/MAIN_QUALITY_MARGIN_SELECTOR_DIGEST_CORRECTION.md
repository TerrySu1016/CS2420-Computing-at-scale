# Pre-execution selector identity correction

Review of the newly sealed, unexecuted v2 dispatch found that the v3 freezer
still compared the selection-generator digest with the original selector's
filename, although the extension uses select_main_confirmation_v2.py. This
would reject the intended selection before any calibration construction.

Preserve that unexecuted dispatch, its launch and all its sources. The v4
freezer changes the expected generator filename to the extended selector and
pins itself under its new filename. The v3 dispatch uses that freezer. All
selection rules, numerical code, endpoint families, thresholds and evaluation
procedures are unchanged. No independent selection or main launch existed
when the issue was found; no confirmation result was observed.

This is an execution-identity correction, not another statistical trial.
