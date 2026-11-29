"""praisonai_motion: generic building blocks shared by the film engine and other pipelines (auto-video).

    from praisonai_motion.flow import Flow, LocalExecutor, RunPyExecutor
    from praisonai_motion.preflight import Preflight

Nothing in this package imports film code: films plug in through YAML (tools/preflight.yaml, tools/flows/*.yaml) and
hook modules named there.
"""
__version__ = "0.1.0"
