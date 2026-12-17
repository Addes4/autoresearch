theorem exampleAddOne (n : Nat) (h : n = 0) : 1 + n = n + 1 := by
  rw [h]
