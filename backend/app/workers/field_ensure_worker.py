"""Thin executable adapter for the field-owned ensure worker use case."""

from app.features.field.application.ensure_worker import (  # noqa: F401
    ensure_step,
    main,
    run_forever,
    survey_step,
)

if __name__ == "__main__":
    main()
