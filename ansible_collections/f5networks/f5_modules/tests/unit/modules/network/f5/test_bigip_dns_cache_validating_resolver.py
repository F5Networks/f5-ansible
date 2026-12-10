# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import os
import json
import pytest
import runpy
import sys

if sys.version_info < (2, 7):
    pytestmark = pytest.mark.skip("F5 Ansible modules require Python >= 2.7")

from ansible.module_utils import basic
from ansible.module_utils.basic import AnsibleModule

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_cache_validating_resolver import (
    ApiParameters, ModuleParameters, ModuleManager, ArgumentSpec, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache import DnsCacheManager
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


fixture_path = os.path.join(os.path.dirname(__file__), 'fixtures')
fixture_data = {}

PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_cache_validating_resolver'
URI = 'https://localhost:443/mgmt/tm/ltm/dns/cache/validating-resolver/'
UTILS = 'ansible_collections.f5networks.f5_modules.plugins.module_utils'

FULL_ARGS = dict(
    description='Validating resolver',
    app_service='/Common/foo.app/foo',
    allowed_query_time=300,
    answer_default_zones=True,
    forward_zones=[dict(name='ext.example.com', nameservers=[dict(address='8.8.8.8')])],
    ignore_cd=True,
    key_cache_size=2097152,
    local_zones=[dict(name='internal.example.net', type='static')],
    max_concurrent_queries=2048,
    max_concurrent_tcp=40,
    max_concurrent_udp=16384,
    msg_cache_size=2097152,
    nameserver_cache_count=20000,
    prefetch_key=False,
    randomize_query_name_case=False,
    response_policy_zones=[dict(name='blocklist_rpz', action='nxdomain', logs_and_stats_only=False)],
    root_hints=['198.41.0.4'],
    route_domain='0',
    rrset_cache_size=20971520,
    rrset_rotate='query-id',
    trust_anchors=['example.com. 3600 IN DS 12345 8 2 49FD46E6'],
    unwanted_query_reply_threshold=1000000,
    use_ipv4=True,
    use_ipv6=False,
    use_tcp=True,
    use_udp=True,
)

FULL_PAYLOAD = dict(
    name='full',
    partition='Common',
    description='Validating resolver',
    appService='/Common/foo.app/foo',
    allowedQueryTime=300,
    answerDefaultZones='yes',
    forwardZones=[dict(name='ext.example.com', nameservers=[dict(name='8.8.8.8:53')])],
    ignoreCd='yes',
    keyCacheSize=2097152,
    localZones=[dict(tmName='internal.example.net', type='static')],
    maxConcurrentQueries=2048,
    maxConcurrentTcp=40,
    maxConcurrentUdp=16384,
    msgCacheSize=2097152,
    nameserverCacheCount=20000,
    prefetchKey='no',
    randomizeQueryNameCase='no',
    responsePolicyZones=[dict(name='/Common/blocklist_rpz', action='nxdomain', logsAndStatsOnly='no')],
    rootHints=['198.41.0.4'],
    routeDomain='/Common/0',
    rrsetCacheSize=20971520,
    rrsetRotate='query-id',
    trustAnchors=['example.com. 3600 IN DS 12345 8 2 49FD46E6'],
    unwantedQueryReplyThreshold=1000000,
    useIpv4='yes',
    useIpv6='no',
    useTcp='yes',
    useUdp='yes',
)


def load_fixture(name):
    path = os.path.join(fixture_path, name)

    if path in fixture_data:
        return fixture_data[path]

    with open(path) as f:
        data = f.read()

    try:
        data = json.loads(data)
    except Exception:
        pass

    fixture_data[path] = data
    return data


class FakeResponse(object):
    def __init__(self, status=200, body=None):
        self.status = status
        self.content = body
        self._body = body or {}

    def json(self):
        return self._body


class TestParameters(unittest.TestCase):
    def test_module_parameters(self):
        p = ModuleParameters(params=dict(name='full', partition='Common', **FULL_ARGS))
        assert p.description == 'Validating resolver'
        assert p.trust_anchors == ['example.com. 3600 IN DS 12345 8 2 49FD46E6']
        assert p.ignore_cd == 'yes'
        assert p.prefetch_key == 'no'
        assert p.key_cache_size == 2097152
        assert p.forward_zones == [dict(name='ext.example.com', nameservers=['8.8.8.8:53'])]
        assert p.route_domain == '/Common/0'
        assert p.response_policy_zones[0]['logs_and_stats_only'] == 'no'

    def test_api_parameters(self):
        p = ApiParameters(params=load_fixture('load_ltm_dns_cache_validating_resolver_1.json'))
        assert p.name == 'full'
        assert p.trust_anchors == ['example.com. 3600 IN DS 12345 8 2 49FD46E6']
        assert p.ignore_cd == 'yes'
        assert p.prefetch_key == 'no'
        assert p.key_cache_size == 2097152
        assert p.root_hints == ['198.41.0.4']
        assert p.response_policy_zones[0]['logs_and_stats_only'] == 'no'

    def test_argument_spec(self):
        spec = ArgumentSpec().argument_spec
        assert spec['key_cache_size']['no_log'] is False
        assert 'nameserver_ttl' not in spec
        assert 'dlv_anchors' not in spec
        assert spec['rrset_rotate']['choices'] == ['none', 'query-id']


class TestAppServiceQualification(unittest.TestCase):
    # The device always returns app_service fully qualified (for example
    # /Common/foo.app/foo), regardless of how it was set. Without qualifying
    # the module value the same way, the module never compares equal to the
    # device's value and reports a change on every run. Confirmed against a
    # live BIG-IP 17.5.1 device.
    def test_module_value_is_qualified_even_when_not_fully_qualified(self):
        p = ModuleParameters(params=dict(name='foo', app_service='foo.app/foo'))
        assert p.app_service == '/Common/foo.app/foo'

    def test_module_value_matches_device_value_for_idempotency(self):
        want = ModuleParameters(params=dict(name='foo', app_service='foo.app/foo'))
        have = ApiParameters(params=dict(appService='/Common/foo.app/foo'))
        assert want.app_service == have.app_service


class TestManager(unittest.TestCase):
    def setUp(self):
        self.spec = ArgumentSpec()
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch(MODULE + '.tmos_version'),
            patch(MODULE + '.send_teem'),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def manager(self, **args):
        set_module_args(dict(name='full', provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        return mm

    def existing(self, mm):
        mm.exists = Mock(return_value=True)
        mm.client.api.get = Mock(
            return_value=FakeResponse(status=200, body=load_fixture('load_ltm_dns_cache_validating_resolver_1.json'))
        )
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

    def test_create_sends_every_property(self):
        # FULL_ARGS includes a populated local_zones, so create_on_device() takes the
        # tmsh path: minimal POST, then tmsh for local_zones, then PATCH for everything
        # else (see create_on_device() ordering note in dns_cache.py).
        mm = self.manager(**FULL_ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(side_effect=[
            FakeResponse(status=200, body={}),
            FakeResponse(status=200, body={'commandResult': ''}),
        ])
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.post.call_args_list[0][0][0] == URI
        assert mm.client.api.post.call_args_list[0][1]['json'] == dict(name='full', partition='Common')
        assert mm.client.api.post.call_args_list[1][0][0] == 'https://localhost:443/mgmt/tm/util/bash'
        assert mm.client.api.patch.call_args[0][0] == URI + '~Common~full'
        expected = dict(FULL_PAYLOAD)
        del expected['name']
        del expected['partition']
        del expected['localZones']
        assert mm.client.api.patch.call_args[1]['json'] == expected
        assert results['ignore_cd'] == 'yes'
        assert results['key_cache_size'] == 2097152
        assert results['trust_anchors'] == ['example.com. 3600 IN DS 12345 8 2 49FD46E6']

    def test_create_check_mode_reports_change_without_writing(self):
        mm = self.manager(_ansible_check_mode=True, **FULL_ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()

    def test_idempotent_when_device_matches(self):
        mm = self.manager(**FULL_ARGS)
        self.existing(mm)

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_idempotent_when_app_service_is_not_fully_qualified(self):
        # The device always returns app_service fully qualified, so a module value
        # that is not already fully qualified must still compare equal to it.
        args = dict(FULL_ARGS)
        args['app_service'] = 'foo.app/foo'
        mm = self.manager(**args)
        self.existing(mm)

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_idempotent_when_anchor_whitespace_differs(self):
        mm = self.manager(trust_anchors=['example.com.   3600 IN DS 12345 8 2   49FD46E6'])
        self.existing(mm)

        assert mm.exec_module()['changed'] is False

    def test_update_validating_resolver_properties(self):
        mm = self.manager(ignore_cd=False, key_cache_size=4194304, prefetch_key=True)
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[0][0] == URI + '~Common~full'
        assert mm.client.api.patch.call_args[1]['json'] == dict(
            ignoreCd='no', keyCacheSize=4194304, prefetchKey='yes',
        )

    def test_update_anchors(self):
        mm = self.manager(
            trust_anchors=['other.example. 3600 IN DS 1 8 2 AA', 'example.com. 3600 IN DS 12345 8 2 49FD46E6'],
        )
        self.existing(mm)

        mm.exec_module()

        assert mm.client.api.patch.call_args[1]['json'] == dict(
            trustAnchors=['other.example. 3600 IN DS 1 8 2 AA', 'example.com. 3600 IN DS 12345 8 2 49FD46E6'],
        )

    def test_clear_anchors_and_lists(self):
        mm = self.manager(
            trust_anchors=['none'], root_hints=['none'], forward_zones='none',
            local_zones='none', response_policy_zones='none',
        )
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[1]['json'] == dict(
            trustAnchors=[], rootHints=[], forwardZones=[],
            localZones=[], responsePolicyZones=[],
        )

    def test_remove(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.delete.call_args[0][0] == URI + '~Common~full'

    def test_update_error_raises(self):
        mm = self.manager(ignore_cd=False)
        self.existing(mm)
        mm.client.api.patch = Mock(return_value=FakeResponse(status=409, body={'code': 409}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()


class TestMain(unittest.TestCase):
    def setUp(self):
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch(MODULE + '.tmos_version'),
            patch(MODULE + '.send_teem'),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def test_main_exits_with_results(self):
        set_module_args(dict(name='full', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(name='full', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')

    @pytest.mark.filterwarnings('ignore::RuntimeWarning')
    def test_module_runs_as_a_script(self):
        set_module_args(dict(name='full', provider=PROVIDER))
        with patch(UTILS + '.icontrol.tmos_version'), patch(UTILS + '.teem.send_teem'):
            with patch.object(DnsCacheManager, 'run', return_value={'changed': False}):
                with pytest.raises(SystemExit):
                    runpy.run_module(MODULE, run_name='__main__')
