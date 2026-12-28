import { useNavigate, useParams } from "react-router";
import { useMe, usePolicy, useSavePolicy } from "../api/hooks";
import type { PolicyInput } from "../api/types";
import { PolicyForm } from "../components/PolicyForm";
import { ErrorBox, Loading } from "../components/QueryStatus";

// One page serves both /policies/new and /policies/:policyId.
export function PolicyEditor() {
  const { policyId } = useParams<{ policyId: string }>();
  const id = policyId === undefined ? undefined : Number(policyId);
  const navigate = useNavigate();

  const policy = usePolicy(id);
  const save = useSavePolicy();
  // Only operators change policies. The backend enforces this; the form
  // just doesn't offer what would be refused.
  const readOnly = useMe().data?.role !== "operator";

  if (id !== undefined && Number.isNaN(id)) return <ErrorBox error={new Error(`“${policyId}” is not a policy id.`)} />;
  if (id !== undefined && policy.isPending) return <Loading what="policy" />;
  if (policy.isError) return <ErrorBox error={policy.error} />;

  function handleSubmit(input: PolicyInput) {
    save.mutate({ id, input }, { onSuccess: () => navigate("/policies") });
  }

  return (
    <section className="max-w-3xl">
      <h1 className="mb-6 text-xl font-semibold">{id === undefined ? "New policy" : "Edit policy"}</h1>
      {/*
        key forces a fresh form (fresh useState) whenever the policy changes,
        e.g. going from /policies/3 to /policies/new. The alternative is a
        useEffect that copies props into state, which is the classic misuse.
      */}
      <PolicyForm
        key={id ?? "new"}
        initial={policy.data}
        onSubmit={handleSubmit}
        saving={save.isPending}
        readOnly={readOnly}
        serverError={save.error}
      />
    </section>
  );
}