"""Diagnostics: notes and warnings that travel with the code.

`diagnostic.note` and `diagnostic.warn` attach a message for whoever reads or
runs this file, and neither changes the host. `phantom inspect` lists them,
`phantom check` validates them, and `phantom run` prints them after the host
output. Both need `cap.diagnostics`: with it denied, `phantom run` refuses the
file before the host starts.
"""


def average(readings: list[float]) -> float:
    return sum(readings) / len(readings)


def main() -> None:
    readings = [12.0, 15.5, 11.25]
    print(f"Average of {len(readings)} readings: {average(readings):.2f}")


if __name__ == "__main__":
    main()

#: phantom:0.1.0 diagnostic.note("average() expects at least one reading")
#: phantom:0.1.0 diagnostic.warn("the readings are hard-coded for this example")
