import json
from django.test import SimpleTestCase
from django.urls import reverse

class PwaTests(SimpleTestCase):
    def test_manifest_is_served_at_the_application_root_without_database_access(self):
        self.assertEqual(reverse('pwa-manifest'),'/manifest.webmanifest')
        response=self.client.get(reverse('pwa-manifest'))
        self.assertEqual(response.status_code,200)
        self.assertEqual(response['Content-Type'],'application/manifest+json')
        self.assertEqual(response['Cache-Control'],'no-cache')
        manifest=json.loads(response.content)
        self.assertEqual(manifest['name'],'ChessTrainer')
        self.assertEqual(manifest['start_url'],'/')
        self.assertEqual(manifest['scope'],'/')
        self.assertEqual(manifest['display'],'standalone')
        self.assertEqual({icon['purpose'] for icon in manifest['icons']},{'any','maskable'})

    def test_online_worker_has_root_scope_and_can_be_revalidated(self):
        self.assertEqual(reverse('pwa-service-worker'),'/service-worker.js')
        response=self.client.get(reverse('pwa-service-worker'))
        self.assertEqual(response.status_code,200)
        self.assertEqual(response['Cache-Control'],'no-cache')
        self.assertIn('javascript',response['Content-Type'])
        self.assertContains(response,'Collegamento al server assente')
        self.assertNotContains(response,'__APP_NAME__')
        self.assertNotContains(response,'caches.open')
