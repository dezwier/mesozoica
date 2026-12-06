"""Thin executable adapter for the field-owned ensure worker use case."""

from app.features.field.application.ensure_worker import (  # noqa: F401
    main,
    ensure_step,
    survey_step,
    run_forever,
)

if __name__ == "__main__":
    main()
