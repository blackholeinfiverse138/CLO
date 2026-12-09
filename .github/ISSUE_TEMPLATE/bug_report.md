name: Bug Report
description: Report a defect in the standalone CLO Agent runtime, API, or legal reasoning corpus.
title: "[Bug]: "
labels: ["bug"]
body:
  - type: textarea
    id: summary
    attributes:
      label: Problem Description
      description: Describe the observed vs expected behavior (include `trace_id` or API endpoint if applicable).
    validations:
      required: true
  - type: textarea
    id: reproduction
    attributes:
      label: Reproduction Steps
      placeholder: "python3 -m pytest tests/clo -v"
    validations:
      required: true
