# Failure taxonomy

Supported event rules currently include missed grasp, object drop, collision, wrong-object contact and a missed recovery opportunity after a recoverable event. A rule requires non-empty evidence. Outputs include class, onset timestamp when supplied, supporting evidence, rule name/version and evidence completeness. Without a matching supported event, the classifier returns `unknown_or_ambiguous`.

The event vocabulary is a starting point, not a validated detector. No annotated corpus or detector accuracy is available yet. Simulator task predicates, milestone state machines and human annotation workflows remain to be implemented.
