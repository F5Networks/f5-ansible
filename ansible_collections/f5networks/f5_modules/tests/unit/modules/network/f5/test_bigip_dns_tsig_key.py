# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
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

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_tsig_key import (
    ApiParameters, ModuleParameters, ModuleManager, ArgumentSpec, Difference, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


fixture_path = os.path.join(os.path.dirname(__file__), 'fixtures')
fixture_data = {}

PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_tsig_key'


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


class FakeBadJson(FakeResponse):
    def json(self):
        raise ValueError('not json')


class TestParameters(unittest.TestCase):
    def test_module_parameters(self):
        p = ModuleParameters(params=dict(
            name='key1',
            algorithm='hmacsha1',
            secret='c2VjcmV0',
            update_secret='always',
            description='primary',
            app_service='/Common/foo.app/foo',
            partition='Common',
        ))
        assert p.name == 'key1'
        assert p.algorithm == 'hmacsha1'
        assert p.secret == 'c2VjcmV0'
        assert p.update_secret == 'always'
        assert p.description == 'primary'
        assert p.app_service == '/Common/foo.app/foo'

    def test_module_parameters_unset_values_are_none(self):
        p = ModuleParameters(params=dict(name='key1'))
        assert p.description is None
        assert p.app_service is None
        assert p.algorithm is None
        assert p.secret is None

    def test_module_parameters_none_and_empty_clear_values(self):
        for value in ['none', '']:
            p = ModuleParameters(params=dict(description=value, app_service=value))
            assert p.description == ''
            assert p.app_service == ''

    def test_api_parameters(self):
        p = ApiParameters(params=load_fixture('load_ltm_dns_tsig_key_1.json'))
        assert p.name == 'key1'
        assert p.algorithm == 'hmacsha256'
        assert p.description == 'Key shared with the primary DNS server'
        assert p.app_service == '/Common/foo.app/foo'

    def test_api_parameters_without_optional_values(self):
        p = ApiParameters(params=dict(name='key1', algorithm='hmacmd5'))
        assert p.description is None
        assert p.app_service is None

    def test_argument_spec_defaults(self):
        spec = ArgumentSpec().argument_spec
        assert spec['update_secret']['default'] == 'on_create'
        assert spec['state']['default'] == 'present'
        assert spec['partition']['default'] == 'Common'
        assert spec['secret']['no_log'] is True
        assert spec['algorithm']['choices'] == ['hmacmd5', 'hmacsha1', 'hmacsha256']


class TestDifference(unittest.TestCase):
    def test_secret_is_not_compared_when_on_create(self):
        want = ModuleParameters(params=dict(secret='new', update_secret='on_create'))
        assert Difference(want, ApiParameters(params=dict(secret='$M$old'))).compare('secret') is None

    def test_secret_is_sent_when_always(self):
        want = ModuleParameters(params=dict(secret='new', update_secret='always'))
        assert Difference(want, ApiParameters(params=dict(secret='$M$old'))).compare('secret') == 'new'

    def test_secret_is_not_sent_when_unspecified(self):
        want = ModuleParameters(params=dict(update_secret='always'))
        assert Difference(want, ApiParameters(params=dict(secret='$M$old'))).compare('secret') is None

    def test_algorithm_difference(self):
        have = ApiParameters(params=dict(algorithm='hmacmd5'))
        assert Difference(ModuleParameters(params=dict(algorithm='hmacsha1')), have).compare('algorithm') == 'hmacsha1'
        assert Difference(ModuleParameters(params=dict(algorithm='hmacmd5')), have).compare('algorithm') is None
        assert Difference(ModuleParameters(params=dict()), have).compare('algorithm') is None

    def test_default_compare_without_have_attribute_returns_want(self):
        diff = Difference(ModuleParameters(params=dict(algorithm='hmacsha1')))
        assert diff.compare('algorithm') == 'hmacsha1'

    def test_default_compare_handles_missing_attribute_on_have(self):
        diff = Difference(ModuleParameters(params=dict(algorithm='hmacsha1')), have=object())
        assert diff.compare('algorithm') == 'hmacsha1'

    def test_description_and_app_service_clear_only_when_set(self):
        have = ApiParameters(params=dict(description='old', appService='/Common/foo.app/foo'))
        want = ModuleParameters(params=dict(description='none', app_service='none'))
        diff = Difference(want, have)
        assert diff.compare('description') == ''
        assert diff.compare('app_service') == ''

        bare = Difference(want, ApiParameters(params=dict()))
        assert bare.compare('description') is None
        assert bare.compare('app_service') is None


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
        set_module_args(dict(name='key1', provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        return mm

    def device_key(self, **overrides):
        key = load_fixture('load_ltm_dns_tsig_key_1.json').copy()
        key.update(overrides)
        return ApiParameters(params=key)

    def test_create_sends_all_properties_and_does_not_return_secret(self):
        mm = self.manager(
            algorithm='hmacsha256', secret='c2VjcmV0', description='primary',
            app_service='/Common/foo.app/foo',
        )
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['algorithm'] == 'hmacsha256'
        assert results['description'] == 'primary'
        assert results['app_service'] == '/Common/foo.app/foo'
        assert 'secret' not in results
        uri = mm.client.api.post.call_args[0][0]
        assert uri == 'https://localhost:443/mgmt/tm/ltm/dns/tsig-key/'
        assert mm.client.api.post.call_args[1]['json'] == dict(
            name='key1', partition='Common', algorithm='hmacsha256', secret='c2VjcmV0',
            description='primary', appService='/Common/foo.app/foo',
        )

    def test_create_with_only_secret_leaves_algorithm_to_the_device(self):
        mm = self.manager(secret='c2VjcmV0')
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.post.call_args[1]['json'] == dict(name='key1', partition='Common', secret='c2VjcmV0')

    def test_create_in_other_partition(self):
        mm = self.manager(secret='c2VjcmV0', partition='Foo')
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        mm.exec_module()
        assert mm.client.api.post.call_args[1]['json']['partition'] == 'Foo'

    def test_create_without_secret_raises(self):
        mm = self.manager(algorithm='hmacsha1')
        mm.exists = Mock(return_value=False)

        with pytest.raises(F5ModuleError) as err:
            mm.exec_module()
        assert "'secret' parameter is required" in str(err.value)

    def test_create_without_secret_raises_in_check_mode(self):
        mm = self.manager(_ansible_check_mode=True)
        mm.exists = Mock(return_value=False)

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_create_check_mode_reports_change_without_writing(self):
        mm = self.manager(secret='c2VjcmV0', _ansible_check_mode=True)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()

    def test_idempotent_when_device_matches(self):
        mm = self.manager(
            algorithm='hmacsha256', description='Key shared with the primary DNS server',
            app_service='/Common/foo.app/foo',
        )
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock()

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_secret_is_ignored_for_existing_key_on_create(self):
        mm = self.manager(secret='different')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock()

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_update_algorithm_sends_only_the_change(self):
        mm = self.manager(algorithm='hmacsha1', secret='ignored')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['algorithm'] == 'hmacsha1'
        assert mm.client.api.patch.call_args[0][0] == 'https://localhost:443/mgmt/tm/ltm/dns/tsig-key/~Common~key1'
        assert mm.client.api.patch.call_args[1]['json'] == dict(algorithm='hmacsha1')

    def test_update_secret_always_rotates_the_secret(self):
        mm = self.manager(secret='rotated', update_secret='always')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert 'secret' not in results
        assert mm.client.api.patch.call_args[1]['json'] == dict(secret='rotated')

    def test_update_secret_always_without_secret_is_noop(self):
        mm = self.manager(update_secret='always')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())

        assert mm.exec_module()['changed'] is False

    def test_update_description_and_app_service(self):
        mm = self.manager(description='new', app_service='/Common/bar.app/bar')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

        mm.exec_module()

        assert mm.client.api.patch.call_args[1]['json'] == dict(description='new', appService='/Common/bar.app/bar')

    def test_clear_description_and_app_service(self):
        mm = self.manager(description='none', app_service='')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='', appService='')

    def test_clear_is_idempotent_when_nothing_is_set(self):
        mm = self.manager(description='none', app_service='none')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(
            return_value=ApiParameters(params=dict(name='key1', algorithm='hmacmd5'))
        )

        assert mm.exec_module()['changed'] is False

    def test_update_check_mode_reports_change_without_writing(self):
        mm = self.manager(description='new', _ansible_check_mode=True)
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.patch.assert_not_called()

    def test_absent_when_key_missing_is_noop(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=False)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is False
        mm.client.api.delete.assert_not_called()

    def test_absent_removes_existing_key(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.delete.call_args[0][0] == 'https://localhost:443/mgmt/tm/ltm/dns/tsig-key/~Common~key1'

    def test_absent_check_mode_reports_change_without_writing(self):
        mm = self.manager(state='absent', _ansible_check_mode=True)
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.delete.assert_not_called()

    def test_absent_raises_when_key_still_exists(self):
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
        assert mm.client.api.get.call_args[0][0] == 'https://localhost:443/mgmt/tm/ltm/dns/tsig-key/~Common~key1'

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

    def test_exists_unhandled_status_is_falsy(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=418, body={}))
        assert not mm.exists()

    def test_exists_bad_json_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exists()

    def test_read_current_from_device(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body=load_fixture('load_ltm_dns_tsig_key_1.json')))

        have = mm.read_current_from_device()

        assert have.algorithm == 'hmacsha256'
        assert have.app_service == '/Common/foo.app/foo'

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

    def test_create_on_device_error_raises(self):
        mm = self.manager(secret='c2VjcmV0')
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=400, body={'message': 'bad'}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_create_on_device_bad_json_raises(self):
        mm = self.manager(secret='c2VjcmV0')
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_update_on_device_error_raises(self):
        mm = self.manager(description='new')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
        mm.client.api.patch = Mock(return_value=FakeResponse(status=409, body={'code': 409}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_update_on_device_bad_json_raises(self):
        mm = self.manager(description='new')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=self.device_key())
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
        set_module_args(dict(name='key1', secret='c2VjcmV0', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(name='key1', secret='c2VjcmV0', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')

    def test_invalid_algorithm_is_rejected(self):
        set_module_args(dict(name='key1', secret='c2VjcmV0', algorithm='hmacsha512', provider=PROVIDER))
        spec = ArgumentSpec()
        with pytest.raises(SystemExit):
            AnsibleModule(argument_spec=spec.argument_spec, supports_check_mode=spec.supports_check_mode)
