"""Mitmproxy script entrypoint — imports mira.proxy.addon as a normal module."""
from mira.proxy.addon import build_default_addon

addons = [build_default_addon()]
