# TaskForge environment for pallets/click @ 8.5.1
# Hermetic build: the repository snapshot (exactly base_commit, .git included,
# no remote) and pinned wheels ship in this build context, so the image builds
# identically offline and the agent cannot fetch future upstream history.
FROM python:3.12-bookworm
ARG BASE_COMMIT=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
ENV PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
COPY repo.tar.gz /tmp/repo.tar.gz
COPY wheels/ /tmp/wheels/
RUN mkdir -p /app \
 && tar -xzf /tmp/repo.tar.gz -C /app \
 && git config --global --add safe.directory /app/repo \
 && test "$(git -C /app/repo rev-parse HEAD)" = "$BASE_COMMIT" \
 && pip install --no-cache-dir --find-links /tmp/wheels flit_core==3.12.0 pytest==9.0.2 iniconfig==2.3.0 pluggy==1.6.0 packaging==26.0 pygments==2.20.0 \
 && pip install --no-cache-dir --no-deps --no-build-isolation -e /app/repo \
 && rm -rf /tmp/wheels /tmp/repo.tar.gz \
 && git config --global user.email "agent@taskforge.local" \
 && git config --global user.name "agent"
WORKDIR /app/repo
