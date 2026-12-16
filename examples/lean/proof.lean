theorem exampleAddOne (n : Nat) : 1 + n = n + 1 := by
  exact Nat.add_comm 1 n
