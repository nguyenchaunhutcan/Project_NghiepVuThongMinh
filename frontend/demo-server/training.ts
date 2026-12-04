import { readFileSync } from 'node:fs';

export type TrainingInfo = { trainedAt: string; dataSession: string; samples: number; modelId: string };

const jobs = new Map<number, { state: 'running' | 'failed'; error?: string }>();

export function trainedModel(horizon: number): TrainingInfo | null {
  try {
    return JSON.parse(readFileSync(new URL(`./.trained/vnindex-t${horizon}.json`, import.meta.url), 'utf8')).info;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return null;
    throw error;
  }
}

export function trainingStatus(horizon: number) {
  const model = trainedModel(horizon);
  return {
    state: jobs.get(horizon)?.state ?? (model ? 'ready' : 'idle'),
    error: jobs.get(horizon)?.error,
    model,
  };
}

export function startTraining(horizon: number, train: () => Promise<TrainingInfo>) {
  if (jobs.get(horizon)?.state === 'running') return false;
  jobs.set(horizon, { state: 'running' });
  void train().then(() => {
    jobs.delete(horizon);
  }).catch((error: unknown) => {
    jobs.set(horizon, { state: 'failed', error: error instanceof Error ? error.message : 'Huấn luyện thất bại.' });
  });
  return true;
}
