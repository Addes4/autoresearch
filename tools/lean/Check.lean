import Lean
import Mathlib.Basic.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum.Prime
import Mathlib.Tactic.Ring

/-! Check a small batch in one Lean process. Each input is a term, never a command. -/

set_option autoImplicit false
set_option Elab.async false
set_option maxHeartbeats 200000

namespace CandidateCheck

open Lean Elab Command

structure Request where
  digest : String
  goal : String
  proofs : Array String
  deriving FromJson

structure Result where
  digest : String := ""
  accepted : Bool := false
  attempts : Nat := 0
  axioms : Array String := #[]
  diagnostic : String := ""
  elapsed_ms : Nat := 0
  deriving ToJson

-- A proposition can introduce auxiliary declarations (e.g. a matcher). Keep
-- those for its proofs, but discard each proof's changes and then the goal's.
private def isolated {α : Type} (action : CommandElabM α) : CommandElabM α := do
  let before ← get
  try
    action
  finally
    set before

private def attempt {α : Type} (action : TermElabM α) : CommandElabM (Except String α) := do
  try
    let result ← liftTermElabM <| Core.withCurrHeartbeats <| Term.withoutErrToSorry action
    for message in (← get).messages.toList do
      if message.severity != .information then
        return .error (← message.data.toString)
    return .ok result
  catch error =>
    return .error (← error.toMessageData.toString)

private def closedTerm (source : String) (expected : Expr) : TermElabM Expr := do
  let syntaxTree ← ofExcept (Parser.runParserCategory (← getEnv) `term source)
  let value ← Term.elabTermEnsuringType syntaxTree (some expected)
  Term.synthesizeSyntheticMVarsNoPostponing
  let value ← instantiateMVars value
  if value.hasMVar || value.hasFVar || value.hasSorry then
    throwError "incomplete term: unresolved variable or proof placeholder"
  return value

private def verify (goal : Expr) (source : String) : TermElabM (Array String) := do
  let proof ← closedTerm source goal
  -- With async elaboration off, the kernel must accept the declaration before
  -- we can inspect its transitive dependencies.
  let name := `CandidateCheck.submission
  Lean.addDecl (.thmDecl { name, type := goal, value := proof, levelParams := [] })
  let used ← Lean.collectAxioms name
  for dependency in used do
    unless #[``propext, ``Classical.choice, ``Quot.sound].contains dependency do
      throwError "unexpected axiom: {dependency}"
  return used.map toString

private def checkOne (request : Request) : CommandElabM Result := do
  -- Fully resolve the proposition before the proof is even parsed.
  let target ← attempt (closedTerm request.goal (mkSort .zero))
  match target with
  | .error reason => return { diagnostic := reason }
  | .ok goal =>
    let mut result : Result := {}
    for source in request.proofs do
      result := { result with attempts := result.attempts + 1 }
      match ← isolated (attempt (verify goal source)) with
      | .ok used => return { result with accepted := true, axioms := used }
      | .error reason =>
        if result.attempts == 1 then
          result := { result with diagnostic := reason }
    return result

run_cmd do
  let input ← IO.FS.readFile "requests.json"
  let requests : Array Request ← IO.ofExcept (Json.parse input >>= fromJson?)
  unless 1 ≤ requests.size && requests.size ≤ 8 do
    throwError "expected one to eight goals"
  let mut results := #[]
  for request in requests do
    unless 1 ≤ request.proofs.size && request.proofs.size ≤ 7 do
      throwError "expected one to seven proof terms"
    let start ← IO.monoMsNow
    let result ← isolated (checkOne request)
    results := results.push { result with
      digest := request.digest
      diagnostic := (result.diagnostic.take 600).toString
      elapsed_ms := (← IO.monoMsNow) - start }
  IO.FS.writeFile "results.json" (toJson results).compress

end CandidateCheck
