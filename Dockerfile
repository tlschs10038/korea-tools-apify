# Base image: Apify's Python Actor image with the Apify SDK preinstalled.
FROM apify/actor-python:3.14

# Copy requirements first so dependency installation is cached between builds.
COPY --chown=myuser:myuser requirements.txt ./

RUN echo "Python version:" \
 && python --version \
 && echo "Pip version:" \
 && pip --version \
 && echo "Installing dependencies:" \
 && pip install -r requirements.txt \
 && echo "All installed Python packages:" \
 && pip freeze

# Copy the Actor source.
COPY --chown=myuser:myuser . ./

# Fail the build early if the source has syntax errors.
RUN python -m compileall -q src/

# Entry point: python -m src
CMD ["python", "-m", "src"]
