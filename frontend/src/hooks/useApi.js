import { useState, useEffect, useCallback, useRef } from 'react';

/**
 * ?? API ?? Hook
 * ???? loading?error?data ??????????????
 *
 * @param {Function} apiFn - ?? Promise ? API ??
 * @param {Object} options
 * @param {boolean} options.immediate - ?????? (?? true)
 * @param {number} options.refreshInterval - ??????(ms)?0 ?????
 * @param {Array} options.deps - ??????????????
 * @param {Function} options.onSuccess - ????
 * @param {Function} options.onError - ????
 * @returns {{ data, loading, error, refresh, setData }}
 */
export function useApi(apiFn, options = {}) {
  const {
    immediate = true,
    refreshInterval = 0,
    deps = [],
    onSuccess,
    onError,
  } = options;

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(immediate);
  const [error, setError] = useState(null);
  const mountedRef = useRef(true);
  const intervalRef = useRef(null);

  const execute = useCallback(async (...args) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFn(...args);
      if (mountedRef.current) {
        // axios ?? { data, status, ... }?? res.data
        const result = res?.data !== undefined ? res.data : res;
        setData(result);
        onSuccess?.(result);
      }
      return res;
    } catch (err) {
      if (mountedRef.current) {
        const msg = err?.response?.data?.detail || err?.message || '请求失败';
        setError(msg);
        onError?.(err);
      }
      throw err;
    } finally {
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, [apiFn, onSuccess, onError]);

  useEffect(() => {
    mountedRef.current = true;
    if (immediate) {
      execute();
    }
    return () => {
      mountedRef.current = false;
    };
  }, [execute, immediate, ...deps]);

  // ????
  useEffect(() => {
    if (refreshInterval > 0 && immediate) {
      intervalRef.current = setInterval(() => {
        if (mountedRef.current) {
          execute();
        }
      }, refreshInterval);
    }
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [refreshInterval, execute, immediate]);

  return { data, loading, error, refresh: execute, setData };
}

/**
 * ????? ? ???????????????
 */
export function useApiMutation(apiFn) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const execute = useCallback(async (...args) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFn(...args);
      return res?.data !== undefined ? res.data : res;
    } catch (err) {
      const msg = err?.response?.data?.detail || err?.message || '请求失败';
      setError(msg);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [apiFn]);

  return { execute, loading, error };
}

export default useApi;
