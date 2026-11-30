class ModuleRegistry:
    def __init__(self):
        self.modules = []

    def register(self, module):
        self.modules.append(module)

    def dispatch(self, query: str):
        """Find a supporting math module and return its result."""

        for module in self.modules:
            print("Checking:", module.__class__.__name__)
            print("Module name:", getattr(module, "name", "unknown"))
            print("Query:", repr(query))

            # Check whether this module supports the query.
            try:
                supported = module.supports(query)
                print("Supports result:", supported)

            except Exception as e:
                print(
                    "[Registry Supports Error]",
                    module.__class__.__name__,
                    repr(e),
                )
                continue

            if not supported:
                continue

            print("Matched:", module.__class__.__name__)

            # Solve the query using the matched module.
            try:
                result = module.solve(query)
                print("Module result:", repr(result))

                if result is None:
                    print(
                        "[Registry] Module returned None:",
                        module.__class__.__name__,
                    )
                    continue

                print("[Registry] Solved successfully")
                return result

            except Exception as e:
                print(
                    "[Registry Solve Error]",
                    module.__class__.__name__,
                    repr(e),
                )
                continue

        print("No module matched or no module returned a result")
        return None
