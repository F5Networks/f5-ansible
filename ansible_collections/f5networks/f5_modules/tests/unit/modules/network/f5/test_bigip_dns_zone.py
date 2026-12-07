# -*- coding: utf-8 -*-
#
# Copyright: (c) 2018, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import os
import json
import pytest
import sys

if sys.version_info < (2, 7):
    pytestmark = pytest.mark.skip("F5 Ansible modules require Python >= 2.7")

from ansible.module_utils import basic
from ansible.module_utils.basic import AnsibleModule

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_zone import (
    ApiParameters, ModuleParameters, ModuleManager, ArgumentSpec, Difference, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


fixture_path = os.path.join(os.path.dirname(__file__), 'fixtures')
fixture_data = {}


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


class TestParameters(unittest.TestCase):
    def test_module_parameters(self):
        args = dict(
            name='foo',
            dns_express=dict(
                server='server1',
                enabled=True,
                notify_action='consume',
                allow_notify_from=['1.1.1.1'],
                verify_tsig=True,
                response_policy=False
            ),
            nameservers=[
                'foo', 'bar', 'baz'
            ],
            tsig_server_key='key1'
        )

        p = ModuleParameters(params=args)
        assert p.name == 'foo'
        assert len(p.nameservers) == 3
        assert p.tsig_server_key == '/Common/key1'
        assert p.express_server == '/Common/server1'
        assert p.enabled == 'yes'
        assert p.notify_action == 'consume'
        assert len(p.allow_notify_from) == 1
        assert p.verify_tsig == 'yes'
        assert p.response_policy == 'no'

    def test_api_parameters(self):
        args = load_fixture('load_ltm_dns_zone_1.json')
        p = ApiParameters(params=args)
        assert p.name == 'foo'


class TestManager(unittest.TestCase):
    def setUp(self):
        self.spec = ArgumentSpec()
        self.p1 = patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True)
        self.p2 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_zone.tmos_version')
        self.p3 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_zone.send_teem')
        self.p1.start()
        self.m2 = self.p2.start()
        self.m2.return_value = '14.1.0'
        self.m3 = self.p3.start()
        self.m3.return_value = True

    def tearDown(self):
        self.p1.stop()
        self.p2.stop()
        self.p3.stop()

    def test_create(self, *args):
        # Configure the arguments that would be sent to the Ansible module
        set_module_args(dict(
            name='foo',
            provider=dict(
                server='localhost',
                password='password',
                user='admin'
            )
        ))

        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode
        )
        mm = ModuleManager(module=module)

        # Override methods to force specific logic in the module to happen
        mm.exists = Mock(return_value=False)
        mm.create_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True


PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_zone'
ZONE_URI = 'https://localhost:443/mgmt/tm/ltm/dns/zone/'


class FakeResponse(object):
    def __init__(self, status=200, body=None):
        self.status = status
        self.content = body
        self._body = body or {}

    def json(self):
        return self._body


class FakeBadJson(FakeResponse):
    def json(self):
        raise ValueError('not json')


class TestParameterEdges(unittest.TestCase):
    def test_description_and_app_service_are_passed_through(self):
        p = ModuleParameters(params=dict(description='primary', app_service='/Common/foo.app/foo'))
        assert p.description == 'primary'
        assert p.app_service == '/Common/foo.app/foo'

    def test_description_and_app_service_unset_are_none(self):
        p = ModuleParameters(params=dict(name='foo'))
        assert p.description is None
        assert p.app_service is None

    def test_description_and_app_service_none_and_empty_clear_values(self):
        for value in ['none', '']:
            p = ModuleParameters(params=dict(description=value, app_service=value))
            assert p.description == ''
            assert p.app_service == ''

    def test_api_parameters_description_and_app_service(self):
        args = load_fixture('load_ltm_dns_zone_1.json').copy()
        args.update(description='primary', appService='/Common/foo.app/foo')
        p = ApiParameters(params=args)
        assert p.description == 'primary'
        assert p.app_service == '/Common/foo.app/foo'

    def test_api_parameters_dns_express_properties(self):
        p = ApiParameters(params=load_fixture('load_ltm_dns_zone_1.json'))
        assert p.description is None
        assert p.app_service is None
        assert p.enabled == 'yes'
        assert p.notify_action == 'consume'
        assert p.allow_notify_from == ['1.1.1.1']
        assert p.verify_tsig == 'yes'
        assert p.express_server == '/Common/asd'
        assert p.response_policy == 'no'
        assert p.nameservers == ['/Common/asd']
        assert p.tsig_server_key == '/Common/asd'

    def test_unset_dns_express_values_are_none(self):
        p = ModuleParameters(params=dict(name='foo'))
        assert p.express_server is None
        assert p.enabled is None
        assert p.verify_tsig is None
        assert p.notify_action is None
        assert p.response_policy is None
        assert p.allow_notify_from is None
        assert p.nameservers is None
        assert p.tsig_server_key is None

    def test_dns_express_with_unset_suboptions_are_none(self):
        p = ModuleParameters(params=dict(dns_express=dict(
            server=None, enabled=None, verify_tsig=None, notify_action=None,
            response_policy=None, allow_notify_from=None,
        )))
        assert p.express_server is None
        assert p.enabled is None
        assert p.verify_tsig is None
        assert p.notify_action is None
        assert p.response_policy is None
        assert p.allow_notify_from is None

    def test_clearing_values_map_to_empty_string(self):
        for value in ['none', '']:
            p = ModuleParameters(params=dict(
                dns_express=dict(server=value, allow_notify_from=[value]),
                nameservers=[value],
                tsig_server_key=value,
            ))
            assert p.express_server == ''
            assert p.allow_notify_from == ''
            assert p.nameservers == ''
            assert p.tsig_server_key == ''

    def test_boolean_dns_express_values_are_flattened(self):
        p = ModuleParameters(params=dict(dns_express=dict(enabled=False, verify_tsig=False, response_policy=True)))
        assert p.enabled == 'no'
        assert p.verify_tsig == 'no'
        assert p.response_policy == 'yes'


class TestDifference(unittest.TestCase):
    def have(self, **overrides):
        args = load_fixture('load_ltm_dns_zone_1.json').copy()
        args.update(overrides)
        return ApiParameters(params=args)

    def test_description(self):
        have = self.have(description='old')
        assert Difference(ModuleParameters(params=dict(description='new')), have).compare('description') == 'new'
        assert Difference(ModuleParameters(params=dict(description='old')), have).compare('description') is None
        assert Difference(ModuleParameters(params=dict(description='none')), have).compare('description') == ''
        assert Difference(ModuleParameters(params=dict()), have).compare('description') is None
        assert Difference(ModuleParameters(params=dict(description='')), self.have()).compare('description') is None

    def test_app_service(self):
        have = self.have(appService='/Common/foo.app/foo')
        assert Difference(ModuleParameters(params=dict(app_service='/Common/bar.app/bar')), have).compare('app_service') == '/Common/bar.app/bar'
        assert Difference(ModuleParameters(params=dict(app_service='/Common/foo.app/foo')), have).compare('app_service') is None
        assert Difference(ModuleParameters(params=dict(app_service='none')), have).compare('app_service') == ''
        assert Difference(ModuleParameters(params=dict()), have).compare('app_service') is None
        assert Difference(ModuleParameters(params=dict(app_service='')), self.have()).compare('app_service') is None

    def test_express_server(self):
        have = self.have()
        assert Difference(ModuleParameters(params=dict()), have).compare('express_server') is None
        assert Difference(ModuleParameters(params=dict(dns_express=dict(server='asd'))), have).compare('express_server') is None
        assert Difference(ModuleParameters(params=dict(dns_express=dict(server='other'))), have).compare('express_server') == '/Common/other'
        assert Difference(ModuleParameters(params=dict(dns_express=dict(server='none'))), have).compare('express_server') == ''
        bare = ApiParameters(params=dict(name='foo'))
        assert Difference(ModuleParameters(params=dict(dns_express=dict(server='none'))), bare).compare('express_server') is None

    def test_tsig_server_key(self):
        have = self.have()
        assert Difference(ModuleParameters(params=dict()), have).compare('tsig_server_key') is None
        assert Difference(ModuleParameters(params=dict(tsig_server_key='asd')), have).compare('tsig_server_key') is None
        assert Difference(ModuleParameters(params=dict(tsig_server_key='other')), have).compare('tsig_server_key') == '/Common/other'
        assert Difference(ModuleParameters(params=dict(tsig_server_key='none')), have).compare('tsig_server_key') == ''
        bare = ApiParameters(params=dict(name='foo'))
        assert Difference(ModuleParameters(params=dict(tsig_server_key='none')), bare).compare('tsig_server_key') is None

    def test_lists(self):
        have = self.have()
        assert Difference(ModuleParameters(params=dict(nameservers=['asd'])), have).compare('nameservers') is None
        assert Difference(ModuleParameters(params=dict(nameservers=['asd', 'b'])), have).compare('nameservers') == ['/Common/asd', '/Common/b']
        assert Difference(ModuleParameters(params=dict(nameservers=['none'])), have).compare('nameservers') == []
        allow = ModuleParameters(params=dict(dns_express=dict(allow_notify_from=['2.2.2.2'])))
        assert Difference(allow, have).compare('allow_notify_from') == ['2.2.2.2']

    def test_default_compare(self):
        have = self.have()
        assert Difference(ModuleParameters(params=dict(dns_express=dict(enabled=False))), have).compare('enabled') == 'no'
        assert Difference(ModuleParameters(params=dict(dns_express=dict(enabled=True))), have).compare('enabled') is None

    def test_default_compare_handles_missing_attribute_on_have(self):
        diff = Difference(ModuleParameters(params=dict(dns_express=dict(enabled=False))), have=object())
        assert diff.compare('enabled') == 'no'


class TestZoneManager(unittest.TestCase):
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
        set_module_args(dict(name='foo', provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        return mm

    def device_zone(self, **overrides):
        args = load_fixture('load_ltm_dns_zone_1.json').copy()
        args.update(overrides)
        return ApiParameters(params=args)

    def existing(self, mm, **overrides):
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_zone(**overrides))
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

    def test_create_with_no_options_sends_only_the_name(self):
        mm = self.manager()
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.post.call_args[0][0] == ZONE_URI
        assert mm.client.api.post.call_args[1]['json'] == dict(name='foo', partition='Common')

    def test_create_sends_every_supported_property(self):
        mm = self.manager(
            description='primary', app_service='/Common/foo.app/foo',
            dns_express=dict(
                server='asd', enabled=True, notify_action='repeat', allow_notify_from=['1.1.1.1'],
                verify_tsig=False, response_policy=True,
            ),
            nameservers=['ns1', 'ns2'], tsig_server_key='key1',
        )
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['description'] == 'primary'
        assert results['app_service'] == '/Common/foo.app/foo'
        assert mm.client.api.post.call_args[1]['json'] == dict(
            name='foo', partition='Common', description='primary', appService='/Common/foo.app/foo',
            dnsExpressEnabled='yes', dnsExpressAllowNotify=['1.1.1.1'], dnsExpressNotifyAction='repeat',
            dnsExpressNotifyTsigVerify='no', dnsExpressServer='/Common/asd', responsePolicy='yes',
            transferClients=['/Common/ns1', '/Common/ns2'], serverTsigKey='/Common/key1',
        )

    def test_create_check_mode_reports_change_without_writing(self):
        mm = self.manager(_ansible_check_mode=True)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()

    def test_idempotent_when_device_matches(self):
        mm = self.manager(
            description='primary', app_service='/Common/foo.app/foo',
            dns_express=dict(
                server='asd', enabled=True, notify_action='consume', allow_notify_from=['1.1.1.1'],
                verify_tsig=True, response_policy=False,
            ),
            nameservers=['asd'], tsig_server_key='asd',
        )
        self.existing(mm, description='primary', appService='/Common/foo.app/foo')

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_update_description_and_app_service_sends_only_the_change(self):
        mm = self.manager(description='new', app_service='/Common/bar.app/bar')
        self.existing(mm, description='old', appService='/Common/foo.app/foo')

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.patch.call_args[0][0] == ZONE_URI + '~Common~foo'
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='new', appService='/Common/bar.app/bar')

    def test_clear_description_and_app_service(self):
        mm = self.manager(description='none', app_service='')
        self.existing(mm, description='old', appService='/Common/foo.app/foo')

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='', appService='')

    def test_clear_is_idempotent_when_nothing_is_set(self):
        mm = self.manager(description='none', app_service='none')
        self.existing(mm)

        assert mm.exec_module()['changed'] is False

    def test_update_dns_express_settings(self):
        mm = self.manager(dns_express=dict(
            enabled=False, notify_action='bypass', verify_tsig=False, response_policy=True,
            server='other', allow_notify_from=['2.2.2.2'],
        ))
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[1]['json'] == dict(
            dnsExpressEnabled='no', dnsExpressNotifyAction='bypass', dnsExpressNotifyTsigVerify='no',
            responsePolicy='yes', dnsExpressServer='/Common/other', dnsExpressAllowNotify=['2.2.2.2'],
        )

    def test_clear_lists_server_and_key(self):
        mm = self.manager(
            dns_express=dict(server='none', allow_notify_from=['none']),
            nameservers=['none'], tsig_server_key='none',
        )
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[1]['json'] == dict(
            dnsExpressServer='', dnsExpressAllowNotify=[], transferClients=[], serverTsigKey='',
        )

    def test_update_check_mode_reports_change_without_writing(self):
        mm = self.manager(description='new', _ansible_check_mode=True)
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        mm.client.api.patch.assert_not_called()

    def test_absent_when_missing_is_noop(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=False)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is False
        mm.client.api.delete.assert_not_called()

    def test_absent_removes_existing_zone(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.delete.call_args[0][0] == ZONE_URI + '~Common~foo'

    def test_absent_check_mode_reports_change_without_writing(self):
        mm = self.manager(state='absent', _ansible_check_mode=True)
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.delete.assert_not_called()

    def test_absent_raises_when_zone_still_exists(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))

        with pytest.raises(F5ModuleError) as err:
            mm.exec_module()
        assert 'Failed to delete' in str(err.value)

    def test_remove_from_device_error_raises(self):
        mm = self.manager(state='absent')
        mm.client.api.delete = Mock(return_value=FakeResponse(status=400, body='in use'))

        with pytest.raises(F5ModuleError) as err:
            mm.remove_from_device()
        assert 'in use' in str(err.value)

    def test_exists_false_on_404_status(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=404, body={}))
        assert mm.exists() is False

    def test_exists_false_on_404_code_in_body(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={'code': 404}))
        assert mm.exists() is False

    def test_exists_true_on_200_status(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={}))
        assert mm.exists() is True

    def test_exists_true_on_200_code_in_body(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=202, body={'code': 200}))
        assert mm.exists() is True

    def test_exists_error_with_message_raises_message(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=500, body={'message': 'broken'}))

        with pytest.raises(F5ModuleError) as err:
            mm.exists()
        assert 'broken' in str(err.value)

    def test_exists_error_without_message_raises_content(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=401, body={'code': 401}))

        with pytest.raises(F5ModuleError):
            mm.exists()

    def test_exists_bad_json_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exists()

    def test_read_current_from_device(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body=load_fixture('load_ltm_dns_zone_1.json')))

        assert mm.read_current_from_device().tsig_server_key == '/Common/asd'

    def test_read_current_from_device_error_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=500, body={'message': 'boom'}))

        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()

    def test_read_current_from_device_bad_json_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()

    def test_create_error_raises(self):
        mm = self.manager()
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=400, body={'message': 'bad'}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_create_bad_json_raises(self):
        mm = self.manager()
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_update_error_raises(self):
        mm = self.manager(description='new')
        self.existing(mm)
        mm.client.api.patch = Mock(return_value=FakeResponse(status=409, body={'code': 409}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_update_bad_json_raises(self):
        mm = self.manager(description='new')
        self.existing(mm)
        mm.client.api.patch = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_deprecation_warnings_are_announced(self):
        mm = self.manager()
        mm.client.module.deprecate = Mock()
        mm._announce_deprecations({'__warnings': [{'msg': 'old option', 'version': '2.0.0'}]})
        mm.client.module.deprecate.assert_called_once_with(msg='old option', version='2.0.0')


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
        set_module_args(dict(name='foo', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(name='foo', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')
