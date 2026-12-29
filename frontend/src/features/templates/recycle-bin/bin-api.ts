/* The change that only the recycle bin's page asks the API for. */
import {deleteForGood} from '@/api/sdk.gen';

export async function purgeTemplate(id: string): Promise<void> {
  await deleteForGood({path: {template_id: id}, throwOnError: true});
}
