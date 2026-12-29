"""Demo data: synthetic learners and course passages. No real learner records; minors are out of scope."""

from __future__ import annotations

from app.store import Store

LEARNERS = [
    {"id": "LRN-0001", "pseudonym": "learner-alpha", "age_band": "adult", "opt_in_memory": False},
    {"id": "LRN-0002", "pseudonym": "learner-beta", "age_band": "adult", "opt_in_memory": True},
    {"id": "LRN-0003", "pseudonym": "learner-gamma", "age_band": "under_18", "opt_in_memory": False},
]

PASSAGES = [
    {"id": "STAT-101-mean", "course": "Intro to Statistics", "topic": "mean",
     "title": "The mean",
     "text": "The mean is the average of a set of numbers: add all values and divide by how many there are. "
             "The mean is sensitive to outliers, so one very large value can pull it far from the typical value."},
    {"id": "STAT-101-median", "course": "Intro to Statistics", "topic": "median",
     "title": "The median",
     "text": "The median is the middle value when the data are sorted. With an even count it is the average of the two "
             "middle values. The median resists outliers, which makes it a better summary for skewed income data."},
    {"id": "STAT-101-stddev", "course": "Intro to Statistics", "topic": "standard deviation",
     "title": "Standard deviation",
     "text": "Standard deviation measures how spread out values are around the mean. A small standard deviation means "
             "the values cluster tightly; a large one means they vary widely."},
    {"id": "STAT-101-corr", "course": "Intro to Statistics", "topic": "correlation",
     "title": "Correlation is not causation",
     "text": "Correlation measures how two variables move together, from minus one to plus one. A strong correlation "
             "does not prove that one variable causes the other; a third factor may drive both."},
    {"id": "PY-101-lists", "course": "Python for Beginners", "topic": "lists",
     "title": "Lists",
     "text": "A list is an ordered, mutable collection written with square brackets. You can append items, index them "
             "from zero, and slice them to get a sub-list."},
    {"id": "PY-101-dicts", "course": "Python for Beginners", "topic": "dictionaries",
     "title": "Dictionaries",
     "text": "A dictionary maps keys to values and is written with curly braces. Look up a value by its key, and use "
             "get with a default when a key may be missing."},
    {"id": "PY-101-functions", "course": "Python for Beginners", "topic": "functions",
     "title": "Functions",
     "text": "A function is defined with def, takes parameters and returns a value with return. Functions let you reuse "
             "code and name a step of a program."},
    {"id": "PY-101-exceptions", "course": "Python for Beginners", "topic": "exceptions",
     "title": "Handling exceptions",
     "text": "Wrap code that can fail in a try block and handle the error in an except block. Catch the specific "
             "exception type you expect rather than every error."},
    {"id": "LA-101-vectors", "course": "Linear Algebra", "topic": "vectors",
     "title": "Vectors",
     "text": "A vector is an ordered list of numbers that represents a point or a direction. Vectors can be added "
             "component by component and scaled by a number."},
    {"id": "LA-101-dot", "course": "Linear Algebra", "topic": "dot product",
     "title": "The dot product",
     "text": "The dot product multiplies matching components of two vectors and adds the results. It is zero when the "
             "vectors are perpendicular and it measures how much two vectors point the same way."},
    {"id": "LA-101-matmul", "course": "Linear Algebra", "topic": "matrix multiplication",
     "title": "Matrix multiplication",
     "text": "To multiply matrices A and B, each entry of the result is the dot product of a row of A with a column of B. "
             "The number of columns of A must equal the number of rows of B."},
    {"id": "LA-101-eigen", "course": "Linear Algebra", "topic": "eigenvalues",
     "title": "Eigenvalues and eigenvectors",
     "text": "An eigenvector of a matrix only changes length when the matrix is applied to it. The scale factor is the "
             "eigenvalue, found by solving the characteristic equation."},
]

# Labelled questions for retrieval recall: (question, expected passage id). Five per passage.
LABELLED_QUESTIONS = [
    ("How do I find the average of a set of numbers?", "STAT-101-mean"),
    ("Why does one huge value move the mean so much?", "STAT-101-mean"),
    ("What does the mean sum and divide by?", "STAT-101-mean"),
    ("Is the average affected by outliers?", "STAT-101-mean"),
    ("What is the mean of the set when the data have an extreme value?", "STAT-101-mean"),
    ("What is the middle value when the data are sorted?", "STAT-101-median"),
    ("How is the median found for an even count of values?", "STAT-101-median"),
    ("Why is the median better for skewed income data?", "STAT-101-median"),
    ("Does the median resist outliers?", "STAT-101-median"),
    ("What value sits in the middle of sorted data?", "STAT-101-median"),
    ("How spread out are values around the mean?", "STAT-101-stddev"),
    ("What does a large standard deviation tell me?", "STAT-101-stddev"),
    ("Do the values cluster tightly when the standard deviation is small?", "STAT-101-stddev"),
    ("How do I measure variation of values around the mean?", "STAT-101-stddev"),
    ("What does spread mean for the standard deviation?", "STAT-101-stddev"),
    ("Does a strong correlation prove causation?", "STAT-101-corr"),
    ("How do two variables move together?", "STAT-101-corr"),
    ("What range does correlation fall in from minus one to plus one?", "STAT-101-corr"),
    ("Can a third factor drive both variables in a correlation?", "STAT-101-corr"),
    ("Is correlation the same as causation?", "STAT-101-corr"),
    ("How do I write an ordered mutable collection with square brackets?", "PY-101-lists"),
    ("How do I append items to a list and index from zero?", "PY-101-lists"),
    ("How do I slice a list to get a sub-list?", "PY-101-lists"),
    ("What is an ordered list of items in Python?", "PY-101-lists"),
    ("How do I get an item by index in a list?", "PY-101-lists"),
    ("How do I look up a value by its key in a dictionary?", "PY-101-dicts"),
    ("How do I avoid an error when a key may be missing in a dictionary?", "PY-101-dicts"),
    ("What do curly braces with keys and values create in Python?", "PY-101-dicts"),
    ("Which method gives a default value for a dictionary key?", "PY-101-dicts"),
    ("How do I map keys to values in Python?", "PY-101-dicts"),
    ("How do I define a function with def and return a value?", "PY-101-functions"),
    ("Why should I put code in a function that I can reuse?", "PY-101-functions"),
    ("What do function parameters do in Python?", "PY-101-functions"),
    ("How do I name a step of a program as a function?", "PY-101-functions"),
    ("What does return do inside a function?", "PY-101-functions"),
    ("How do I handle an error with try and except?", "PY-101-exceptions"),
    ("Should I catch every error or a specific exception type?", "PY-101-exceptions"),
    ("What goes in the except block when code can fail?", "PY-101-exceptions"),
    ("How do I wrap risky code in a try block?", "PY-101-exceptions"),
    ("Which exception type should I catch when a file is missing?", "PY-101-exceptions"),
    ("How do I add two vectors component by component?", "LA-101-vectors"),
    ("What does scaling a vector by a number do?", "LA-101-vectors"),
    ("What is an ordered list of numbers that represents a direction?", "LA-101-vectors"),
    ("How are vectors added in linear algebra?", "LA-101-vectors"),
    ("What is a point or direction written as numbers in a list?", "LA-101-vectors"),
    ("How do I multiply matching components of two vectors and add them?", "LA-101-dot"),
    ("When is the dot product zero?", "LA-101-dot"),
    ("What does the dot product say about vectors pointing the same way?", "LA-101-dot"),
    ("Are two vectors perpendicular if their dot product is zero?", "LA-101-dot"),
    ("How do I measure how much two vectors point the same direction?", "LA-101-dot"),
    ("How do I multiply two matrices entry by entry?", "LA-101-matmul"),
    ("How many columns of A must match the rows of B?", "LA-101-matmul"),
    ("What is each entry of a matrix product?", "LA-101-matmul"),
    ("Which dot product gives an entry of A times B?", "LA-101-matmul"),
    ("What rule decides whether two matrices can be multiplied?", "LA-101-matmul"),
    ("What vector only changes length when a matrix is applied?", "LA-101-eigen"),
    ("What is the scale factor called for an eigenvector?", "LA-101-eigen"),
    ("How do I find eigenvalues from the characteristic equation?", "LA-101-eigen"),
    ("What happens to an eigenvector when the matrix is applied?", "LA-101-eigen"),
    ("What is an eigenvector of a matrix?", "LA-101-eigen"),
]

# Filler question on a topic the course does not cover, to check the tutor does not invent an answer.
OUT_OF_COURSE = "What is the best recipe for lasagna?"


def seed(store: Store) -> None:
    if store.list("learner"):
        return
    for learner in LEARNERS:
        store.put("learner", learner)
    for passage in PASSAGES:
        store.put("passage", passage)
