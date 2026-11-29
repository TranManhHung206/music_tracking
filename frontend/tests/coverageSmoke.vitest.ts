import { describe, expect, it } from 'vitest';
import {
  formatListeningDuration,
  getListeningFrequencyLabel,
  isRealSpotifyId,
} from '../src/utils/analyticsFormatters.ts';
import {
  normalizeMarkdownInput,
  sanitizeMarkdownUrl,
} from '../src/components/assistant/markdownUtils.ts';

describe('M1-COVERAGE Vitest full-scope smoke tests', () => {
  it('formats durations and frequency labels deterministically', () => {
    expect(formatListeningDuration(25 * 60000, 0)).toBe('25 phút');
    expect(formatListeningDuration(0, 4.5)).toBe('4.5 giờ');
    expect(getListeningFrequencyLabel(200, 'week')).toBe('Cuồng nhiệt');
    expect(isRealSpotifyId('mock_track_1')).toBe(false);
    expect(isRealSpotifyId('4uLU6hMCjMI75M1A2tKUQC')).toBe(true);
  });

  it('sanitizes URLs and closes dangling fenced markdown blocks', () => {
    expect(sanitizeMarkdownUrl('javascript:alert(1)')).toBeNull();
    expect(sanitizeMarkdownUrl('https://open.spotify.com')).toBe('https://open.spotify.com/');
    expect(normalizeMarkdownInput('```python\nprint(1)')).toBe('```python\nprint(1)\n```');
  });
});
