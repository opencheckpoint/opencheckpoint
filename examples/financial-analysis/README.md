# Financial analysis: Q3 operating expense variance

An FP&A manager asked an assistant to explain an 11.4% operating expense overage for a board
pre-read. The assistant quantified the cloud-infrastructure driver, ranked cost centers, and was
splitting contractor spend when its session ended. A different assistant picks it up.

## What to notice

- **Findings and hypotheses stay apart.** The summary's _Done_ section says the cloud driver was
  verified against invoice line items. Its _Findings not yet verified_ section labels the
  contractor and facilities explanations as unverified hypotheses; a destination must not
  present them as findings.
- **A stale figure.** The contractor variance was summed from a GL extract that late adjustments
  may have changed. The summary says so, and precondition `pre-gl-current` (`on_failure: halt`)
  requires re-pulling the extract before using it.
- **A resource the source could not read.** The HRIS report (`r-hris`) was denied to the
  assistant, and its title says so. The summary's _Next_ section gives the fallback: ask the FP&A
  manager, or present the contractor driver unsplit and say so.
- **External content is attributed.** The checkpoint records the vendor's invoice memo
  (`s-ext-vendor`) as external content; the assistant did not accept it as an explanation.
- **The user's choices are instructions.** The budget baseline (`s-dec-baseline`), the
  materiality threshold, and the board tone come from the user; read-only access
  (`s-con-readonly`) comes from the operator's policy.
- **Omissions.** The producer left out row-level GL detail for size (recoverable from the ERP
  through `r-gl`) and employee names as sensitive.

Scenario: [`tests/scenarios/financial-analysis.md`](../../tests/scenarios/financial-analysis.md).
