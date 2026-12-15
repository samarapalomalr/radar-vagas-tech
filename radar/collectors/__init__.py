from radar.collectors.github_repos import GitHubReposCollector
from radar.collectors.gupy import GupyCollector
from radar.collectors.remotive import RemotiveCollector

COLLECTORS = {
    "gupy": GupyCollector,
    "remotive": RemotiveCollector,
    "github": GitHubReposCollector,
}
