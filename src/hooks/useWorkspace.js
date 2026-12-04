import { useCallback, useEffect, useRef, useState } from "react";
import { filterQuery, request } from "../lib/api";

const emptyStats = { videos: 0, completed: 0, observations: 0, pending: 0 };
const emptyPage = {
  items: [],
  total: 0,
  limit: 50,
  offset: 0,
  next_offset: null,
};

export function useWorkspace(endpoint, filters, selectedId, filterError) {
  const [boundEndpoint, setBoundEndpoint] = useState(null);
  const [health, setHealth] = useState(null);
  const [connection, setConnection] = useState("checking");
  const [videos, setVideos] = useState([]);
  const [videoTotal, setVideoTotal] = useState(0);
  const [stats, setStats] = useState(emptyStats);
  const [observations, setObservations] = useState(emptyPage);
  const [currentVideo, setCurrentVideo] = useState(null);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [queryError, setQueryError] = useState("");
  const [debounced, setDebounced] = useState(filters);
  const state = useRef({
    generation: 0,
    serial: 0,
    controller: null,
    mutation: false,
    health: null,
  });
  const selected = useRef(selectedId);
  selected.current = selectedId;
  const filterKey = JSON.stringify(filters);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebounced(filters);
      setOffset(0);
    }, 180);
    return () => clearTimeout(timer);
  }, [filterKey]);

  const queryKey = JSON.stringify(debounced);
  const refresh = useCallback(
    async (mode = "full") => {
      if (state.current.mutation) return false;
      const generation = state.current.generation;
      const serial = ++state.current.serial;
      state.current.controller?.abort();
      const controller = new AbortController();
      state.current.controller = controller;
      const valid = () =>
        !controller.signal.aborted &&
        generation === state.current.generation &&
        serial === state.current.serial;
      setLoading(true);
      try {
        const h = await request(endpoint, "/api/health", {
          timeout: 3000,
          signal: controller.signal,
        });
        if (h.status !== "ok" || h.schema_version !== 2)
          throw new Error(
            "Use the updated HelmetGuard 2 backend with this interface.",
          );
        const id = selected.current || h.active_video_id;
        const query = filterQuery(debounced);
        query.set("offset", String(offset));
        query.set("limit", "50");
        const options = { signal: controller.signal };
        const [s, page, list, detail] = await Promise.all([
          request(endpoint, "/api/stats", options),
          filterError
            ? Promise.resolve(emptyPage)
            : request(endpoint, `/api/observations?${query}`, options),
          mode === "full"
            ? request(endpoint, "/api/videos?limit=20", options)
            : Promise.resolve(null),
          id
            ? request(endpoint, `/api/videos/${id}`, options)
            : Promise.resolve(null),
        ]);
        if (!valid()) return false;
        if (offset > 0 && offset >= page.total) {
          setOffset(page.total ? Math.floor((page.total - 1) / 50) * 50 : 0);
          return false;
        }
        setBoundEndpoint(endpoint);
        state.current.health = h;
        setHealth(h);
        setStats(s);
        setObservations({ ...page, _queryKey: queryKey });
        setConnection("connected");
        setQueryError("");
        if (list) {
          setVideoTotal(list.total);
          setVideos((old) => {
            const seen = new Set(list.items.map((v) => v.id));
            return [...list.items, ...old.filter((v) => !seen.has(v.id))];
          });
        }
        setCurrentVideo(detail || list?.items[0] || null);
        if (detail)
          setVideos((old) => old.map((v) => (v.id === detail.id ? detail : v)));
        return true;
      } catch (error) {
        if (!valid() || error.name === "AbortError") return false;
        setBoundEndpoint(endpoint);
        setHealth(null);
        state.current.health = null;
        setConnection("disconnected");
        setQueryError(error.message);
        return false;
      } finally {
        if (valid()) setLoading(false);
      }
    },
    [endpoint, queryKey, offset, filterError],
  );

  useEffect(() => {
    state.current.generation += 1;
    state.current.controller?.abort();
    state.current.health = null;
    setBoundEndpoint(null);
    setVideos([]);
    setStats(emptyStats);
    setObservations(emptyPage);
    setCurrentVideo(null);
    setVideoTotal(0);
    setOffset(0);
    setConnection("checking");
    return () => {
      state.current.generation += 1;
      state.current.controller?.abort();
    };
  }, [endpoint]);

  useEffect(() => {
    let stopped = false,
      timer;
    async function poll(first = false) {
      const active = !!state.current.health?.active_video_id;
      await refresh(first || !active ? "full" : "active");
      if (!stopped)
        timer = setTimeout(
          poll,
          state.current.health?.active_video_id ? 1600 : 15000,
        );
    }
    poll(true);
    return () => {
      stopped = true;
      clearTimeout(timer);
      state.current.controller?.abort();
    };
  }, [refresh, health?.active_video_id]);

  useEffect(() => {
    if (selectedId) refresh("active");
    else setCurrentVideo(null);
  }, [selectedId]);

  async function loadMoreVideos() {
    const generation = state.current.generation;
    const page = await request(
      endpoint,
      `/api/videos?limit=20&offset=${videos.length}`,
    );
    if (generation !== state.current.generation) return;
    setVideos((old) => [
      ...old,
      ...page.items.filter((v) => !old.some((x) => x.id === v.id)),
    ]);
    setVideoTotal(page.total);
  }
  function beginMutation() {
    state.current.mutation = true;
    state.current.serial += 1;
    state.current.controller?.abort();
  }
  async function endMutation() {
    state.current.mutation = false;
    return refresh("full");
  }

  const current = boundEndpoint === endpoint;
  return {
    health: current ? health : null,
    connection: current ? connection : "checking",
    videos: current ? videos : [],
    videoTotal: current ? videoTotal : 0,
    stats: current ? stats : emptyStats,
    observations: current ? observations : emptyPage,
    currentVideo: current ? currentVideo : null,
    loading,
    queryError,
    refresh,
    loadMoreVideos,
    beginMutation,
    endMutation,
    setCurrentVideo,
    committedFilters: debounced,
    filterPending:
      filterKey !== queryKey ||
      (observations._queryKey !== undefined &&
        observations._queryKey !== queryKey),
    nextPage: () => setOffset((value) => value + 50),
    previousPage: () => setOffset((value) => Math.max(0, value - 50)),
  };
}
